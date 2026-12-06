"""Orchestrator Agent: coordinates all 7 specialist agents with fault tolerance and compliance gating."""

from dataclasses import dataclass, field
from typing import Dict, List, Set

from src.agents.base import BaseAgent
from src.agents.client_profiling import ClientProfilingAgent
from src.agents.compliance import ComplianceAgent
from src.agents.market_intelligence import MarketIntelligenceAgent
from src.agents.portfolio_allocation import PortfolioAllocationAgent
from src.agents.portfolio_monitoring import PortfolioMonitoringAgent
from src.agents.risk_management import RiskManagementAgent
from src.agents.trade_execution import TradeExecutionAgent
from src.core.config import get_settings
from src.core.logging_config import logger
from src.database.repository import PortfolioRepository
from src.models.domain import AgentDecisionLog, ClientProfile, MarketSnapshot, ProposedTrade
from src.models.enums import AgentStatus
from src.portfolio.rebalancer import compute_portfolio_valuation, generate_rebalance_trades
from src.simulation.cashflows import apply_monthly_cashflow
from src.simulation.market_data import ASSET_ORDER, MarketDataGenerator
from src.utils.locks import ClientLockManager
from src.utils.math_utils import compute_sharpe_ratio


@dataclass
class MonthStepMetrics:
    month: int
    clients_processed: int = 0
    rebalances_triggered: int = 0
    trades_proposed: int = 0
    trades_approved: int = 0
    trades_executed: int = 0
    trades_rejected: int = 0
    compliance_latency_ms: List[float] = field(default_factory=list)
    execution_latency_ms: List[float] = field(default_factory=list)


class OrchestratorAgent(BaseAgent):
    agent_name = "OrchestratorAgent"
    role = "Multi-Agent Pipeline & Fault-Tolerant Coordinator"
    responsibilities = [
        "Coordinate execution order across all 7 specialist agents",
        "Manage transient failure retries and transaction consistency",
        "Guarantee mandatory compliance approval prior to trade execution",
    ]

    def __init__(self, lock_manager: ClientLockManager | None = None) -> None:
        self.lock_manager = lock_manager or ClientLockManager()
        self.profiling_agent = ClientProfilingAgent()
        self.market_agent = MarketIntelligenceAgent()
        self.allocation_agent = PortfolioAllocationAgent()
        self.risk_agent = RiskManagementAgent()
        self.compliance_agent = ComplianceAgent()
        self.execution_agent = TradeExecutionAgent(lock_manager=self.lock_manager)
        self.monitoring_agent = PortfolioMonitoringAgent()

    def process_month(
        self,
        repo: PortfolioRepository,
        market_gen: MarketDataGenerator,
        month: int,
        executed_order_ids: Set[str],
    ) -> MonthStepMetrics:
        """Execute one full multi-agent simulation cycle across all independent clients."""
        import time

        settings = get_settings()
        metrics = MonthStepMetrics(month=month)
        events_buffer: List[AgentDecisionLog] = []

        # 1. Market Intelligence Agent analyzes market conditions
        market_snapshot, market_log = self.market_agent.analyze_market(market_gen, month)
        events_buffer.append(market_log)

        client_rows = repo.list_client_rows()
        cash_monthly_rate = market_snapshot.monthly_returns.get("CASH", 0.04 / 12.0)

        for c_row in client_rows:
            client_id = c_row.client_id
            retries = 0
            max_retries = 2
            while True:
                try:
                    self._process_single_client(
                        repo=repo,
                        client_id=client_id,
                        market=market_snapshot,
                        cash_monthly_rate=cash_monthly_rate,
                        executed_order_ids=executed_order_ids,
                        risk_free_annual=settings.risk_free_rate_annual,
                        events_buffer=events_buffer,
                        metrics=metrics,
                    )
                    metrics.clients_processed += 1
                    break
                except Exception as exc:
                    retries += 1
                    logger.warning(
                        "Client %s month %d failed (attempt %d): %s",
                        client_id,
                        month,
                        retries,
                        exc,
                    )
                    if retries > max_retries:
                        events_buffer.append(
                            self.make_log(
                                summary=f"Orchestrator aborted retry for {client_id} M{month}: {exc}",
                                status=AgentStatus.ERROR,
                                client_id=client_id,
                                month=month,
                            )
                        )
                        raise
                    time.sleep(0.01)

        events_buffer.append(
            self.make_log(
                summary=(
                    f"Month {month} completed: {metrics.clients_processed} clients, "
                    f"{metrics.rebalances_triggered} rebalances, "
                    f"{metrics.trades_executed} executed / {metrics.trades_rejected} rejected"
                ),
                status=AgentStatus.COMPLETED,
                month=month,
                details={
                    "clients_processed": metrics.clients_processed,
                    "rebalances": metrics.rebalances_triggered,
                    "executed": metrics.trades_executed,
                    "rejected": metrics.trades_rejected,
                },
            )
        )
        repo.save_agent_events(events_buffer)
        return metrics

    def _process_single_client(
        self,
        repo: PortfolioRepository,
        client_id: str,
        market: MarketSnapshot,
        cash_monthly_rate: float,
        executed_order_ids: Set[str],
        risk_free_annual: float,
        events_buffer: List[AgentDecisionLog],
        metrics: MonthStepMetrics,
    ) -> None:
        import time

        with self.lock_manager.acquire_client(client_id):
            client_row = repo.get_client_row(client_id)
            raw_profile = repo.get_client_profile(client_id)
            assert raw_profile is not None

            # 2. Client Profiling Agent validates suitability & constraints
            client, prof_log = self.profiling_agent.validate_and_enrich_profile(
                raw_profile, month=market.month
            )
            if market.month == 0:
                events_buffer.append(prof_log)

            holdings = repo.get_client_holdings(client_id)
            cash_balance = float(client_row.cash_balance)

            # 3. Apply monthly yield & client cashflows (skip scheduled cashflow at initial month 0)
            shortfall = 0.0
            if market.month > 0:
                cash_balance, cf_res = apply_monthly_cashflow(
                    current_cash=cash_balance,
                    scheduled_cashflow=client.monthly_cashflow,
                    cash_monthly_rate=cash_monthly_rate,
                )
                shortfall = cf_res.withdrawal_shortfall
                repo.update_client_cash(client_id, cash_balance)

            # 4. Risk Management Agent evaluates pre-trade portfolio risk
            risk, new_peak, new_max_dd, derisk_mult, risk_log = self.risk_agent.assess_portfolio(
                client=client,
                holdings=holdings,
                cash_balance=cash_balance,
                market=market,
                peak_value=float(client_row.peak_value),
                max_drawdown_seen=float(client_row.max_drawdown_seen),
            )
            if risk.requires_derisking or market.month == 0 or market.month % 6 == 0:
                events_buffer.append(risk_log)

            # 5. Portfolio Monitoring Agent checks drift, cash shortfall, or risk triggers
            prev_target_weights = repo.get_client_target_weights(client_id)
            should_rebalance, reasons, max_drift, mon_log = self.monitoring_agent.evaluate_rebalance_need(
                client=client,
                holdings=holdings,
                cash_balance=cash_balance,
                prices=market.prices,
                target_weights=prev_target_weights,
                risk=risk,
                month=market.month,
                withdrawal_shortfall=shortfall,
            )
            if should_rebalance or market.month == 0:
                events_buffer.append(mon_log)

            # 6. Portfolio Allocation -> Compliance -> Trade Execution
            if should_rebalance:
                metrics.rebalances_triggered += 1
                target, alloc_log = self.allocation_agent.generate_target_allocation(
                    client=client,
                    market=market,
                    derisk_multiplier=derisk_mult,
                )
                repo.set_client_target_weights(client_id, target.weights)
                if target.fallback_used or market.month == 0 or market.month % 6 == 0:
                    events_buffer.append(alloc_log)

                proposed_trades = generate_rebalance_trades(
                    client=client,
                    target=target,
                    holdings=holdings,
                    cash_balance=cash_balance,
                    prices=market.prices,
                    month=market.month,
                )

                for trade in proposed_trades:
                    metrics.trades_proposed += 1
                    live_holdings = repo.get_client_holdings(client_id)
                    live_cash = float(repo.get_client_row(client_id).cash_balance)

                    t0 = time.perf_counter()
                    comp_res, comp_log = self.compliance_agent.validate_and_audit(
                        repo=repo,
                        trade=trade,
                        client=client,
                        holdings=live_holdings,
                        cash_balance=live_cash,
                        prices=market.prices,
                        executed_order_ids=executed_order_ids,
                        market=market,
                    )
                    metrics.compliance_latency_ms.append((time.perf_counter() - t0) * 1000.0)

                    if comp_res.approved:
                        metrics.trades_approved += 1
                    else:
                        metrics.trades_rejected += 1
                        events_buffer.append(comp_log)

                    t1 = time.perf_counter()
                    exec_rec, exec_log = self.execution_agent.execute_trade(
                        repo=repo,
                        trade=trade,
                        compliance=comp_res,
                        executed_order_ids=executed_order_ids,
                    )
                    metrics.execution_latency_ms.append((time.perf_counter() - t1) * 1000.0)

                    if exec_rec.status.value == "EXECUTED":
                        metrics.trades_executed += 1
                    else:
                        events_buffer.append(exec_log)

            # 7. Post-trade valuation, performance tracking, and snapshot persistence
            final_holdings = repo.get_client_holdings(client_id)
            final_cash = float(repo.get_client_row(client_id).cash_balance)
            post_risk, post_peak, post_max_dd, _, _ = self.risk_agent.assess_portfolio(
                client=client,
                holdings=final_holdings,
                cash_balance=final_cash,
                market=market,
                peak_value=new_peak,
                max_drawdown_seen=new_max_dd,
            )
            repo.update_client_risk_tracking(client_id, post_peak, post_max_dd)

            total_val, final_weights = compute_portfolio_valuation(
                final_holdings, final_cash, market.prices
            )
            prev_snaps = repo.get_client_snapshots(client_id)
            prev_val = prev_snaps[-1].total_value if prev_snaps else client.initial_capital
            monthly_ret = ((total_val / prev_val) - 1.0) if prev_val > 0 else 0.0
            cum_ret = ((total_val / client.initial_capital) - 1.0) if client.initial_capital > 0 else 0.0

            ret_history = [s.monthly_return for s in prev_snaps if s.month > 0]
            if market.month > 0:
                ret_history.append(monthly_ret)
            sharpe = compute_sharpe_ratio(ret_history, risk_free_annual)

            repo.save_portfolio_snapshot(
                client_id=client_id,
                month=market.month,
                total_value=round(total_val, 2),
                cash_balance=round(final_cash, 2),
                monthly_return=round(monthly_ret, 6),
                cumulative_return=round(cum_ret, 6),
                portfolio_volatility=post_risk.portfolio_volatility,
                drawdown=post_risk.current_drawdown,
                sharpe_ratio=round(sharpe, 4),
                risk_score=post_risk.risk_score,
                weights={k: round(v, 6) for k, v in final_weights.items()},
                regime=market.regime.value,
            )

    def execute_manual_trade_with_compliance(
        self,
        repo: PortfolioRepository,
        trade: ProposedTrade,
        client: ClientProfile | None,
        market: MarketSnapshot,
        executed_order_ids: Set[str],
        fail_closed_error: bool = False,
    ):
        """Run a single ad-hoc / manual trade through mandatory Compliance -> Execution."""
        client_id = trade.client_id
        with self.lock_manager.acquire_client(client_id):
            if client is not None:
                holdings = repo.get_client_holdings(client_id)
                cash = float(repo.get_client_row(client_id).cash_balance)
            else:
                holdings = {}
                cash = 0.0

            comp_res, comp_log = self.compliance_agent.validate_and_audit(
                repo=repo,
                trade=trade,
                client=client,
                holdings=holdings,
                cash_balance=cash,
                prices=market.prices,
                executed_order_ids=executed_order_ids,
                market=market,
                fail_closed_simulation_error=fail_closed_error,
            )
            exec_rec, exec_log = self.execution_agent.execute_trade(
                repo=repo,
                trade=trade,
                compliance=comp_res,
                executed_order_ids=executed_order_ids,
            )
            repo.save_agent_events([comp_log, exec_log])
            return comp_res, exec_rec
