"""Transactional database repository supporting SQLite and PostgreSQL backends."""

import json
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple
from sqlalchemy import delete, desc, func, select
from sqlalchemy.orm import Session

from src.core.exceptions import ClientNotFoundError, DuplicateOrderError
from src.database.orm_models import (
    AgentEventORM,
    ClientORM,
    ComplianceAuditORM,
    PortfolioHoldingORM,
    PortfolioSnapshotORM,
    SimulationRunORM,
    TransactionORM,
)
from src.models.domain import (
    AgentDecisionLog,
    ClientProfile,
    ComplianceResult,
    ProposedTrade,
    TradeExecutionRecord,
)
from src.models.enums import LiquidityNeed, MarketRegime, RiskCategory, SimulationStatus


def _orm_to_client_profile(row: ClientORM) -> ClientProfile:
    return ClientProfile(
        client_id=row.client_id,
        name=row.name,
        age=row.age,
        financial_objective=row.financial_objective,
        risk_category=RiskCategory(row.risk_category),
        risk_score=row.risk_score,
        investment_horizon_years=row.investment_horizon_years,
        initial_capital=row.initial_capital,
        liquidity_needs=LiquidityNeed(row.liquidity_needs),
        monthly_cashflow=row.monthly_cashflow,
        restricted_assets=json.loads(row.restricted_assets_json),
        esg_only=row.esg_only,
        max_volatility=row.max_volatility,
        max_drawdown_limit=row.max_drawdown_limit,
        max_single_asset_weight=row.max_single_asset_weight,
        max_equity_weight=row.max_equity_weight,
        min_cash_weight=row.min_cash_weight,
    )


class PortfolioRepository:
    """Data access layer with strict per-client isolation and atomic persistence."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def reset_all_data(self) -> None:
        """Wipe all simulation tables cleanly in dependency order."""
        self.session.execute(delete(AgentEventORM))
        self.session.execute(delete(ComplianceAuditORM))
        self.session.execute(delete(TransactionORM))
        self.session.execute(delete(PortfolioSnapshotORM))
        self.session.execute(delete(PortfolioHoldingORM))
        self.session.execute(delete(ClientORM))
        self.session.execute(delete(SimulationRunORM))
        self.session.flush()

    def create_clients(self, clients: List[ClientProfile]) -> None:
        """Persist initial client profiles with independent cash balances."""
        for c in clients:
            row = ClientORM(
                client_id=c.client_id,
                name=c.name,
                age=c.age,
                financial_objective=c.financial_objective,
                risk_category=c.risk_category.value,
                risk_score=c.risk_score,
                investment_horizon_years=c.investment_horizon_years,
                initial_capital=c.initial_capital,
                cash_balance=c.initial_capital,
                liquidity_needs=c.liquidity_needs.value,
                monthly_cashflow=c.monthly_cashflow,
                restricted_assets_json=json.dumps(c.restricted_assets),
                esg_only=c.esg_only,
                max_volatility=c.max_volatility,
                max_drawdown_limit=c.max_drawdown_limit,
                max_single_asset_weight=c.max_single_asset_weight,
                max_equity_weight=c.max_equity_weight,
                min_cash_weight=c.min_cash_weight,
                peak_value=c.initial_capital,
                max_drawdown_seen=0.0,
            )
            self.session.add(row)
        self.session.flush()

    def get_client_row(self, client_id: str) -> ClientORM:
        row = self.session.get(ClientORM, client_id)
        if row is None:
            raise ClientNotFoundError(f"Client '{client_id}' not found.")
        return row

    def get_client_profile(self, client_id: str) -> Optional[ClientProfile]:
        row = self.session.get(ClientORM, client_id)
        if row is None:
            return None
        return _orm_to_client_profile(row)

    def list_client_rows(self) -> List[ClientORM]:
        stmt = select(ClientORM).order_by(ClientORM.client_id)
        return list(self.session.scalars(stmt).all())

    def get_client_holdings(self, client_id: str) -> Dict[str, float]:
        stmt = select(PortfolioHoldingORM).where(PortfolioHoldingORM.client_id == client_id)
        rows = self.session.scalars(stmt).all()
        return {r.symbol: float(r.quantity) for r in rows if r.quantity > 1e-10}

    def get_client_target_weights(self, client_id: str) -> Dict[str, float]:
        stmt = select(PortfolioHoldingORM).where(PortfolioHoldingORM.client_id == client_id)
        rows = self.session.scalars(stmt).all()
        return {r.symbol: float(r.target_weight) for r in rows}

    def set_client_target_weights(self, client_id: str, weights: Dict[str, float]) -> None:
        existing = {
            r.symbol: r
            for r in self.session.scalars(
                select(PortfolioHoldingORM).where(PortfolioHoldingORM.client_id == client_id)
            ).all()
        }
        for sym, w in weights.items():
            if sym == "CASH":
                continue
            if sym in existing:
                existing[sym].target_weight = float(w)
            elif w > 0.0:
                self.session.add(
                    PortfolioHoldingORM(
                        client_id=client_id,
                        symbol=sym,
                        quantity=0.0,
                        target_weight=float(w),
                    )
                )
        self.session.flush()

    def update_client_cash(self, client_id: str, new_cash: float) -> None:
        row = self.get_client_row(client_id)
        row.cash_balance = float(new_cash)
        self.session.flush()

    def update_client_risk_tracking(
        self, client_id: str, peak_value: float, max_drawdown_seen: float
    ) -> None:
        row = self.get_client_row(client_id)
        row.peak_value = float(peak_value)
        row.max_drawdown_seen = float(max_drawdown_seen)
        self.session.flush()

    def apply_executed_trade_atomically(
        self,
        record: TradeExecutionRecord,
        new_cash_balance: float,
        new_symbol_quantity: float,
    ) -> None:
        """Persist executed trade and update client cash + holding atomically."""
        existing_order = self.session.scalar(
            select(TransactionORM).where(TransactionORM.order_id == record.order_id)
        )
        if existing_order is not None:
            raise DuplicateOrderError(f"Duplicate order_id '{record.order_id}' already persisted.")

        client_row = self.get_client_row(record.client_id)
        client_row.cash_balance = float(new_cash_balance)

        holding_row = self.session.scalar(
            select(PortfolioHoldingORM).where(
                PortfolioHoldingORM.client_id == record.client_id,
                PortfolioHoldingORM.symbol == record.symbol,
            )
        )
        if holding_row is None:
            holding_row = PortfolioHoldingORM(
                client_id=record.client_id,
                symbol=record.symbol,
                quantity=float(new_symbol_quantity),
                target_weight=0.0,
            )
            self.session.add(holding_row)
        else:
            holding_row.quantity = float(new_symbol_quantity)

        self.save_transaction_record(record)
        self.session.flush()

    def save_transaction_record(self, record: TradeExecutionRecord) -> None:
        tx = TransactionORM(
            transaction_id=record.transaction_id,
            order_id=record.order_id,
            client_id=record.client_id,
            month=record.month,
            symbol=record.symbol,
            action=record.action.value,
            quantity=record.quantity,
            execution_price=record.execution_price,
            notional_value=record.notional_value,
            transaction_cost=record.transaction_cost,
            status=record.status.value,
            compliance_decision=record.compliance_decision.value,
            compliance_reason=record.compliance_reason,
            timestamp=record.timestamp,
        )
        self.session.add(tx)
        self.session.flush()

    def save_compliance_audit(self, trade: ProposedTrade, result: ComplianceResult) -> None:
        audit = ComplianceAuditORM(
            order_id=trade.order_id,
            client_id=trade.client_id,
            month=trade.month,
            symbol=trade.symbol,
            action=trade.action.value,
            quantity=trade.quantity,
            notional_value=trade.notional_value,
            decision=result.decision.value,
            checks_passed_json=json.dumps(result.checks_passed),
            rejection_reasons_json=json.dumps(result.rejection_reasons),
            timestamp=result.checked_at,
        )
        self.session.add(audit)
        self.session.flush()

    def get_executed_order_ids(self, client_id: Optional[str] = None) -> Set[str]:
        stmt = select(TransactionORM.order_id)
        if client_id is not None:
            stmt = stmt.where(TransactionORM.client_id == client_id)
        return set(self.session.scalars(stmt).all())

    def save_portfolio_snapshot(
        self,
        client_id: str,
        month: int,
        total_value: float,
        cash_balance: float,
        monthly_return: float,
        cumulative_return: float,
        portfolio_volatility: float,
        drawdown: float,
        sharpe_ratio: float,
        risk_score: float,
        weights: Dict[str, float],
        regime: str,
    ) -> None:
        existing = self.session.scalar(
            select(PortfolioSnapshotORM).where(
                PortfolioSnapshotORM.client_id == client_id,
                PortfolioSnapshotORM.month == month,
            )
        )
        if existing is not None:
            existing.total_value = total_value
            existing.cash_balance = cash_balance
            existing.monthly_return = monthly_return
            existing.cumulative_return = cumulative_return
            existing.portfolio_volatility = portfolio_volatility
            existing.drawdown = drawdown
            existing.sharpe_ratio = sharpe_ratio
            existing.risk_score = risk_score
            existing.weights_json = json.dumps(weights)
            existing.regime = regime
        else:
            snap = PortfolioSnapshotORM(
                client_id=client_id,
                month=month,
                total_value=total_value,
                cash_balance=cash_balance,
                monthly_return=monthly_return,
                cumulative_return=cumulative_return,
                portfolio_volatility=portfolio_volatility,
                drawdown=drawdown,
                sharpe_ratio=sharpe_ratio,
                risk_score=risk_score,
                weights_json=json.dumps(weights),
                regime=regime,
            )
            self.session.add(snap)
        self.session.flush()

    def save_agent_events(self, events: List[AgentDecisionLog]) -> None:
        for ev in events:
            self.session.add(
                AgentEventORM(
                    agent_name=ev.agent_name,
                    client_id=ev.client_id,
                    month=ev.month,
                    status=ev.status.value,
                    summary=ev.summary,
                    details_json=json.dumps(ev.details, default=str),
                    timestamp=ev.timestamp,
                )
            )
        self.session.flush()

    def get_or_create_simulation_run(
        self,
        seed: int = 42,
        market_regime: MarketRegime = MarketRegime.MIXED,
        horizon_months: int = 24,
        client_count: int = 50,
    ) -> SimulationRunORM:
        run = self.session.scalar(
            select(SimulationRunORM).order_by(desc(SimulationRunORM.id)).limit(1)
        )
        if run is None:
            run = SimulationRunORM(
                status=SimulationStatus.IDLE.value,
                seed=seed,
                market_regime=market_regime.value,
                current_month=0,
                horizon_months=horizon_months,
                client_count=client_count,
            )
            self.session.add(run)
            self.session.flush()
        return run

    def update_simulation_run(
        self,
        status: Optional[SimulationStatus] = None,
        current_month: Optional[int] = None,
        seed: Optional[int] = None,
        market_regime: Optional[MarketRegime] = None,
        horizon_months: Optional[int] = None,
        client_count: Optional[int] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
        execution_time_seconds: Optional[float] = None,
        last_error: Optional[str] = None,
    ) -> SimulationRunORM:
        run = self.get_or_create_simulation_run()
        if status is not None:
            run.status = status.value
        if current_month is not None:
            run.current_month = current_month
        if seed is not None:
            run.seed = seed
        if market_regime is not None:
            run.market_regime = market_regime.value
        if horizon_months is not None:
            run.horizon_months = horizon_months
        if client_count is not None:
            run.client_count = client_count
        if started_at is not None:
            run.started_at = started_at
        if completed_at is not None:
            run.completed_at = completed_at
        if execution_time_seconds is not None:
            run.execution_time_seconds = execution_time_seconds
        if last_error is not None:
            run.last_error = last_error
        self.session.flush()
        return run

    def get_client_snapshots(self, client_id: str) -> List[PortfolioSnapshotORM]:
        stmt = (
            select(PortfolioSnapshotORM)
            .where(PortfolioSnapshotORM.client_id == client_id)
            .order_by(PortfolioSnapshotORM.month)
        )
        return list(self.session.scalars(stmt).all())

    def get_all_snapshots(self) -> List[PortfolioSnapshotORM]:
        stmt = select(PortfolioSnapshotORM).order_by(
            PortfolioSnapshotORM.month, PortfolioSnapshotORM.client_id
        )
        return list(self.session.scalars(stmt).all())

    def list_transactions(
        self,
        client_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 200,
        offset: int = 0,
    ) -> Tuple[List[TransactionORM], int]:
        base = select(TransactionORM)
        count_stmt = select(func.count()).select_from(TransactionORM)
        if client_id:
            base = base.where(TransactionORM.client_id == client_id)
            count_stmt = count_stmt.where(TransactionORM.client_id == client_id)
        if status:
            base = base.where(TransactionORM.status == status)
            count_stmt = count_stmt.where(TransactionORM.status == status)

        total = int(self.session.scalar(count_stmt) or 0)
        rows = list(
            self.session.scalars(
                base.order_by(desc(TransactionORM.month), desc(TransactionORM.timestamp))
                .offset(offset)
                .limit(limit)
            ).all()
        )
        return rows, total

    def list_compliance_audits(
        self,
        client_id: Optional[str] = None,
        decision: Optional[str] = None,
        limit: int = 100,
    ) -> List[ComplianceAuditORM]:
        stmt = select(ComplianceAuditORM)
        if client_id:
            stmt = stmt.where(ComplianceAuditORM.client_id == client_id)
        if decision:
            stmt = stmt.where(ComplianceAuditORM.decision == decision)
        stmt = stmt.order_by(desc(ComplianceAuditORM.id)).limit(limit)
        return list(self.session.scalars(stmt).all())

    def count_compliance_stats(self) -> Tuple[int, int, int]:
        total = int(self.session.scalar(select(func.count()).select_from(ComplianceAuditORM)) or 0)
        approved = int(
            self.session.scalar(
                select(func.count())
                .select_from(ComplianceAuditORM)
                .where(ComplianceAuditORM.decision == "APPROVED")
            )
            or 0
        )
        rejected = int(
            self.session.scalar(
                select(func.count())
                .select_from(ComplianceAuditORM)
                .where(ComplianceAuditORM.decision == "REJECTED")
            )
            or 0
        )
        return total, approved, rejected

    def list_agent_events(
        self,
        agent_name: Optional[str] = None,
        limit: int = 150,
    ) -> List[AgentEventORM]:
        stmt = select(AgentEventORM)
        if agent_name:
            stmt = stmt.where(AgentEventORM.agent_name == agent_name)
        stmt = stmt.order_by(desc(AgentEventORM.id)).limit(limit)
        return list(self.session.scalars(stmt).all())

    def get_agent_aggregates(self) -> Dict[str, Dict[str, object]]:
        rows = self.session.execute(
            select(
                AgentEventORM.agent_name,
                func.count(AgentEventORM.id),
                func.max(AgentEventORM.timestamp),
            ).group_by(AgentEventORM.agent_name)
        ).all()
        agg: Dict[str, Dict[str, object]] = {}
        for name, cnt, max_ts in rows:
            latest = self.session.scalar(
                select(AgentEventORM)
                .where(AgentEventORM.agent_name == name)
                .order_by(desc(AgentEventORM.id))
                .limit(1)
            )
            rejected_cnt = int(
                self.session.scalar(
                    select(func.count())
                    .select_from(AgentEventORM)
                    .where(
                        AgentEventORM.agent_name == name,
                        AgentEventORM.status == "WARNING",
                    )
                )
                or 0
            )
            agg[name] = {
                "count": int(cnt),
                "rejected_count": rejected_cnt,
                "last_execution": max_ts,
                "status": latest.status if latest else "IDLE",
                "last_summary": latest.summary if latest else None,
            }
        return agg
