"""Query and aggregation service for dashboard, clients, analytics, compliance, and trades."""

import json
from typing import Any, Dict, List, Optional

from src.agents.base import AGENT_CATALOG
from src.analytics.metrics import aggregate_weights_by_class, compute_client_performance_metrics
from src.core.config import get_settings
from src.core.exceptions import ClientNotFoundError
from src.database.base import get_db_session
from src.database.repository import PortfolioRepository
from src.models.domain import ProposedTrade
from src.models.enums import AgentStatus, ComplianceDecision, SimulationStatus, TradeAction, TransactionStatus
from src.models.schemas import (
    AgentInfoResponse,
    ClientDetailResponse,
    ClientSummaryResponse,
    ComplianceAuditResponse,
    ComplianceSummaryResponse,
    DashboardSummaryResponse,
    HoldingItemResponse,
    ManualTradeRequest,
    TransactionResponse,
)
from src.services.simulation_service import get_simulation_service
from src.simulation.market_data import ASSET_UNIVERSE
import uuid


class PortfolioService:
    """Read & manual trade service bridging FastAPI endpoints and persistence."""

    def __init__(self) -> None:
        self.sim = get_simulation_service()

    def get_dashboard_summary(self) -> DashboardSummaryResponse:
        self.sim.ensure_initialized()
        sim_state = self.sim.get_state()
        breach_report = self.sim.verify_zero_compliance_breaches()

        with get_db_session() as session:
            repo = PortfolioRepository(session)
            clients = repo.list_client_rows()
            all_snaps = repo.get_all_snapshots()
            txs, _ = repo.list_transactions(limit=50000)

            latest_by_client: Dict[str, Any] = {}
            by_month: Dict[int, List[Any]] = {}
            for s in all_snaps:
                latest_by_client[s.client_id] = s
                by_month.setdefault(s.month, []).append(s)

            initial_aum = sum(c.initial_capital for c in clients)
            total_aum = (
                sum(s.total_value for s in latest_by_client.values())
                if latest_by_client
                else initial_aum
            )
            total_ret_pct = ((total_aum / initial_aum) - 1.0) * 100.0 if initial_aum > 0 else 0.0
            avg_risk = (
                sum(s.risk_score for s in latest_by_client.values()) / len(latest_by_client)
                if latest_by_client
                else 0.0
            )

            executed_cnt = sum(1 for t in txs if t.status == TransactionStatus.EXECUTED.value)
            rejected_cnt = sum(
                1
                for t in txs
                if t.status in (TransactionStatus.REJECTED.value, TransactionStatus.FAILED.value)
            )

            # Value-weighted aggregate asset class allocation across all 50 clients
            agg_dollars = {"equities": 0.0, "bonds": 0.0, "etfs": 0.0, "cash": 0.0}
            for s in latest_by_client.values():
                w = json.loads(s.weights_json)
                cls_w = aggregate_weights_by_class(w)
                for k, frac in cls_w.items():
                    agg_dollars[k] += s.total_value * frac

            if total_aum > 0:
                agg_alloc = {k: round(v / total_aum, 4) for k, v in agg_dollars.items()}
            else:
                agg_alloc = {"equities": 0.0, "bonds": 0.0, "etfs": 0.0, "cash": 1.0}

            perf_series: List[Dict[str, Any]] = []
            for m in sorted(by_month.keys()):
                snaps_m = by_month[m]
                aum_m = sum(x.total_value for x in snaps_m)
                avg_dd_m = sum(x.drawdown for x in snaps_m) / len(snaps_m) * 100.0
                avg_sharpe_m = sum(x.sharpe_ratio for x in snaps_m) / len(snaps_m)
                ret_m = ((aum_m / initial_aum) - 1.0) * 100.0 if initial_aum > 0 else 0.0
                perf_series.append(
                    {
                        "month": m,
                        "total_aum": round(aum_m, 2),
                        "return_pct": round(ret_m, 2),
                        "avg_drawdown_pct": round(avg_dd_m, 2),
                        "avg_sharpe": round(avg_sharpe_m, 3),
                        "regime": snaps_m[0].regime,
                    }
                )

            breach_cnt = int(breach_report["breach_count"])
            return DashboardSummaryResponse(
                total_aum=round(total_aum, 2),
                initial_total_aum=round(initial_aum, 2),
                active_clients=len(clients),
                total_return_pct=round(total_ret_pct, 2),
                average_risk_score=round(avg_risk, 1),
                compliance_status="COMPLIANT (0 BREACHES)" if breach_cnt == 0 else f"ALERT ({breach_cnt} BREACHES)",
                compliance_breach_count=breach_cnt,
                executed_transactions=executed_cnt,
                rejected_transactions=rejected_cnt,
                current_month=int(sim_state["current_month"]),
                horizon_months=int(sim_state["horizon_months"]),
                simulation_status=SimulationStatus(sim_state["status"]),
                aggregate_allocation=agg_alloc,
                performance_series=perf_series,
            )

    def list_clients(
        self,
        risk_category: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[ClientSummaryResponse]:
        self.sim.ensure_initialized()
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            rows = repo.list_client_rows()
            all_snaps = repo.get_all_snapshots()
            snaps_by_client: Dict[str, List[Any]] = {}
            for s in all_snaps:
                snaps_by_client.setdefault(s.client_id, []).append(s)

            results: List[ClientSummaryResponse] = []
            for r in rows:
                if risk_category and r.risk_category != risk_category.lower():
                    continue
                if search:
                    q = search.lower().strip()
                    if q not in r.client_id.lower() and q not in r.name.lower() and q not in r.financial_objective.lower():
                        continue

                c_snaps = snaps_by_client.get(r.client_id, [])
                latest = c_snaps[-1] if c_snaps else None
                cur_val = latest.total_value if latest else r.initial_capital
                tot_ret = ((cur_val / r.initial_capital) - 1.0) * 100.0
                sharpe = latest.sharpe_ratio if latest else 0.0

                results.append(
                    ClientSummaryResponse(
                        client_id=r.client_id,
                        name=r.name,
                        age=r.age,
                        financial_objective=r.financial_objective,
                        risk_category=r.risk_category,
                        risk_score=r.risk_score,
                        investment_horizon_years=r.investment_horizon_years,
                        initial_capital=round(r.initial_capital, 2),
                        current_value=round(cur_val, 2),
                        cash_balance=round(r.cash_balance, 2),
                        total_return_pct=round(tot_ret, 2),
                        sharpe_ratio=round(sharpe, 3),
                        max_drawdown_pct=round(r.max_drawdown_seen * 100.0, 2),
                        liquidity_needs=r.liquidity_needs,
                        restricted_assets=json.loads(r.restricted_assets_json),
                        esg_only=r.esg_only,
                        max_volatility=r.max_volatility,
                        max_drawdown_limit=r.max_drawdown_limit,
                    )
                )
            return results

    def get_client_detail(self, client_id: str) -> ClientDetailResponse:
        self.sim.ensure_initialized()
        market = self.sim.get_current_market_snapshot()
        settings = get_settings()

        with get_db_session() as session:
            repo = PortfolioRepository(session)
            r = repo.get_client_row(client_id)
            holdings = repo.get_client_holdings(client_id)
            targets = repo.get_client_target_weights(client_id)
            snaps = repo.get_client_snapshots(client_id)

            latest = snaps[-1] if snaps else None
            cur_val = latest.total_value if latest else r.initial_capital
            weights = json.loads(latest.weights_json) if latest else {"CASH": 1.0}

            holding_items: List[HoldingItemResponse] = []
            for sym, asset in ASSET_UNIVERSE.items():
                if sym == "CASH":
                    qty = r.cash_balance
                    price = 1.0
                else:
                    qty = holdings.get(sym, 0.0)
                    price = market.prices[sym]
                mv = qty * price
                w = mv / cur_val if cur_val > 0 else 0.0
                if mv > 0.01 or targets.get(sym, 0.0) > 0.001 or sym == "CASH":
                    holding_items.append(
                        HoldingItemResponse(
                            symbol=sym,
                            name=asset.name,
                            asset_class=asset.asset_class.value,
                            quantity=round(qty, 4),
                            price=round(price, 2),
                            market_value=round(mv, 2),
                            weight=round(w, 4),
                            target_weight=round(targets.get(sym, weights.get(sym, 0.0)), 4),
                        )
                    )

            perf_hist = [
                {
                    "month": s.month,
                    "total_value": round(s.total_value, 2),
                    "cash_balance": round(s.cash_balance, 2),
                    "monthly_return_pct": round(s.monthly_return * 100.0, 2),
                    "cumulative_return_pct": round(s.cumulative_return * 100.0, 2),
                    "drawdown_pct": round(s.drawdown * 100.0, 2),
                    "volatility_pct": round(s.portfolio_volatility * 100.0, 2),
                    "sharpe_ratio": round(s.sharpe_ratio, 3),
                    "regime": s.regime,
                }
                for s in snaps
            ]

            values = [s.total_value for s in snaps]
            m_rets = [s.monthly_return for s in snaps if s.month > 0]
            metrics = compute_client_performance_metrics(
                values, m_rets, weights, settings.risk_free_rate_annual
            )

            return ClientDetailResponse(
                client_id=r.client_id,
                name=r.name,
                age=r.age,
                financial_objective=r.financial_objective,
                risk_category=r.risk_category,
                risk_score=r.risk_score,
                investment_horizon_years=r.investment_horizon_years,
                initial_capital=round(r.initial_capital, 2),
                current_value=round(cur_val, 2),
                cash_balance=round(r.cash_balance, 2),
                total_return_pct=round(((cur_val / r.initial_capital) - 1.0) * 100.0, 2),
                sharpe_ratio=metrics["sharpe_ratio"],
                max_drawdown_pct=round(r.max_drawdown_seen * 100.0, 2),
                liquidity_needs=r.liquidity_needs,
                restricted_assets=json.loads(r.restricted_assets_json),
                esg_only=r.esg_only,
                max_volatility=r.max_volatility,
                max_drawdown_limit=r.max_drawdown_limit,
                holdings=holding_items,
                performance_history=perf_hist,
                allocation_by_class=aggregate_weights_by_class(weights),
                latest_risk={
                    "annualized_volatility_pct": round(metrics["annualized_volatility"] * 100.0, 2),
                    "diversification_score": metrics["diversification_score"],
                    "max_drawdown_pct": round(r.max_drawdown_seen * 100.0, 2),
                },
            )

    def get_portfolio_analytics(self) -> Dict[str, Any]:
        self.sim.ensure_initialized()
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            clients = repo.list_client_rows()
            all_snaps = repo.get_all_snapshots()
            latest: Dict[str, Any] = {}
            for s in all_snaps:
                latest[s.client_id] = s

            scatter_points = []
            by_risk_cat: Dict[str, List[Dict[str, float]]] = {
                "conservative": [],
                "moderate": [],
                "aggressive": [],
            }
            for c in clients:
                s = latest.get(c.client_id)
                if s is None:
                    continue
                ret_pct = ((s.total_value / c.initial_capital) - 1.0) * 100.0
                vol_pct = s.portfolio_volatility * 100.0
                pt = {
                    "client_id": c.client_id,
                    "name": c.name,
                    "risk_category": c.risk_category,
                    "return_pct": round(ret_pct, 2),
                    "volatility_pct": round(vol_pct, 2),
                    "sharpe_ratio": round(s.sharpe_ratio, 3),
                    "max_drawdown_pct": round(c.max_drawdown_seen * 100.0, 2),
                    "value": round(s.total_value, 2),
                }
                scatter_points.append(pt)
                by_risk_cat.setdefault(c.risk_category, []).append(pt)

            category_summary = {}
            for cat, pts in by_risk_cat.items():
                if pts:
                    category_summary[cat] = {
                        "count": len(pts),
                        "avg_return_pct": round(sum(p["return_pct"] for p in pts) / len(pts), 2),
                        "avg_volatility_pct": round(sum(p["volatility_pct"] for p in pts) / len(pts), 2),
                        "avg_sharpe": round(sum(p["sharpe_ratio"] for p in pts) / len(pts), 3),
                        "avg_max_drawdown_pct": round(sum(p["max_drawdown_pct"] for p in pts) / len(pts), 2),
                    }
                else:
                    category_summary[cat] = {
                        "count": 0,
                        "avg_return_pct": 0.0,
                        "avg_volatility_pct": 0.0,
                        "avg_sharpe": 0.0,
                        "avg_max_drawdown_pct": 0.0,
                    }

            return {
                "risk_return_scatter": scatter_points,
                "category_summary": category_summary,
                "sharpe_distribution": sorted(
                    [{"client_id": p["client_id"], "sharpe": p["sharpe_ratio"], "risk_category": p["risk_category"]} for p in scatter_points],
                    key=lambda x: x["sharpe"],
                    reverse=True,
                ),
            }

    def get_agents_status(self) -> Dict[str, Any]:
        self.sim.ensure_initialized()
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            agg = repo.get_agent_aggregates()
            events = repo.list_agent_events(limit=120)

            agents: List[AgentInfoResponse] = []
            for meta in AGENT_CATALOG:
                name = str(meta["agent_name"])
                stats = agg.get(name, {})
                agents.append(
                    AgentInfoResponse(
                        agent_name=name,
                        role=str(meta["role"]),
                        responsibilities=list(meta["responsibilities"]),
                        status=AgentStatus(stats.get("status", "IDLE")),
                        decisions_count=int(stats.get("count", 0)),
                        rejected_count=int(stats.get("rejected_count", 0)),
                        last_execution=stats.get("last_execution"),
                        last_summary=stats.get("last_summary"),
                    )
                )

            recent_events = [
                {
                    "id": ev.id,
                    "agent_name": ev.agent_name,
                    "client_id": ev.client_id,
                    "month": ev.month,
                    "status": ev.status,
                    "summary": ev.summary,
                    "details": json.loads(ev.details_json),
                    "timestamp": ev.timestamp,
                }
                for ev in events
            ]
            return {"agents": agents, "recent_decisions": recent_events}

    def get_compliance_summary(
        self, client_id: Optional[str] = None, decision: Optional[str] = None, limit: int = 100
    ) -> ComplianceSummaryResponse:
        self.sim.ensure_initialized()
        breaches = self.sim.verify_zero_compliance_breaches()
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            total, approved, rejected = repo.count_compliance_stats()
            audits = repo.list_compliance_audits(client_id=client_id, decision=decision, limit=limit)
            return ComplianceSummaryResponse(
                total_checks=total,
                approved_count=approved,
                rejected_count=rejected,
                compliance_breaches=int(breaches["breach_count"]),
                fail_closed_active=True,
                recent_audits=[
                    ComplianceAuditResponse(
                        audit_id=a.id,
                        order_id=a.order_id,
                        client_id=a.client_id,
                        month=a.month,
                        symbol=a.symbol,
                        action=TradeAction(a.action),
                        quantity=a.quantity,
                        notional_value=a.notional_value,
                        decision=ComplianceDecision(a.decision),
                        checks_passed=json.loads(a.checks_passed_json),
                        rejection_reasons=json.loads(a.rejection_reasons_json),
                        timestamp=a.timestamp,
                    )
                    for a in audits
                ],
            )

    def get_transactions(
        self,
        client_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 200,
        offset: int = 0,
    ) -> Dict[str, Any]:
        self.sim.ensure_initialized()
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            rows, total = repo.list_transactions(
                client_id=client_id, status=status, limit=limit, offset=offset
            )
            items = [
                TransactionResponse(
                    transaction_id=t.transaction_id,
                    order_id=t.order_id,
                    client_id=t.client_id,
                    month=t.month,
                    symbol=t.symbol,
                    action=TradeAction(t.action),
                    quantity=t.quantity,
                    execution_price=t.execution_price,
                    notional_value=t.notional_value,
                    transaction_cost=t.transaction_cost,
                    status=TransactionStatus(t.status),
                    compliance_decision=ComplianceDecision(t.compliance_decision),
                    compliance_reason=t.compliance_reason,
                    timestamp=t.timestamp,
                )
                for t in rows
            ]
            return {"total": total, "items": items}

    def execute_manual_trade(self, req: ManualTradeRequest) -> Dict[str, Any]:
        """Submit a manual trade through full Compliance -> Execution pipeline."""
        self.sim.ensure_initialized()
        market = self.sim.get_current_market_snapshot()
        settings = get_settings()

        if req.symbol not in ASSET_UNIVERSE or req.symbol == "CASH":
            price = 1.0
        else:
            price = market.prices[req.symbol]

        order_id = req.order_id or f"MAN-{req.client_id}-{uuid.uuid4().hex[:10].upper()}"
        notional = round(req.quantity * price, 6)
        cost = round(notional * settings.transaction_cost_rate, 6)

        trade = ProposedTrade(
            order_id=order_id,
            client_id=req.client_id,
            month=market.month,
            symbol=req.symbol,
            action=req.action,
            quantity=req.quantity,
            price=price,
            notional_value=notional,
            estimated_cost=cost,
            reason=req.reason,
            is_rebalance=False,
        )

        with get_db_session() as session:
            repo = PortfolioRepository(session)
            client_profile = repo.get_client_profile(req.client_id)
            executed_ids = repo.get_executed_order_ids(req.client_id)
            comp_res, exec_rec = self.sim.orchestrator.execute_manual_trade_with_compliance(
                repo=repo,
                trade=trade,
                client=client_profile,
                market=market,
                executed_order_ids=executed_ids,
            )
            return {
                "compliance": comp_res.model_dump(),
                "transaction": exec_rec.model_dump(),
            }
