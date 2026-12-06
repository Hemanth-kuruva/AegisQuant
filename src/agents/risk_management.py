"""Risk Management Agent: monitors volatility, concentration, drawdown, and exposure."""

from typing import Dict, List, Tuple
import numpy as np

from src.agents.base import BaseAgent
from src.models.domain import AgentDecisionLog, ClientProfile, MarketSnapshot, RiskAssessment
from src.models.enums import AgentStatus, AssetClass
from src.portfolio.rebalancer import compute_portfolio_valuation
from src.simulation.market_data import ASSET_ORDER, ASSET_UNIVERSE
from src.utils.math_utils import compute_hhi


class RiskManagementAgent(BaseAgent):
    agent_name = "RiskManagementAgent"
    role = "Portfolio Volatility, Concentration & Drawdown Monitor"
    responsibilities = [
        "Calculate portfolio annualized volatility, HHI concentration, and exposures",
        "Monitor drawdown from peak value against client max_drawdown_limit",
        "Trigger de-risking recommendations when risk metrics approach or breach limits",
    ]

    def assess_portfolio(
        self,
        client: ClientProfile,
        holdings: Dict[str, float],
        cash_balance: float,
        market: MarketSnapshot,
        peak_value: float,
        max_drawdown_seen: float,
    ) -> Tuple[RiskAssessment, float, float, float, AgentDecisionLog]:
        """Evaluate live portfolio risk and return updated peak, max_dd, and derisk multiplier."""
        total_value, weights = compute_portfolio_valuation(holdings, cash_balance, market.prices)
        new_peak = max(peak_value, total_value)
        current_dd = (new_peak - total_value) / new_peak if new_peak > 0 else 0.0
        new_max_dd = max(max_drawdown_seen, current_dd)

        cov = np.asarray(market.covariance_matrix, dtype=float)
        w_vec = np.array([weights[sym] for sym in ASSET_ORDER], dtype=float)
        port_vol = float(np.sqrt(max(0.0, w_vec @ cov @ w_vec)))

        non_cash_weights = [weights[s] for s in ASSET_ORDER if s != "CASH"]
        max_single = max(non_cash_weights) if non_cash_weights else 0.0
        hhi = compute_hhi(weights.values())

        equity_exposure = sum(
            weights[s]
            for s in ASSET_ORDER
            if ASSET_UNIVERSE[s].asset_class == AssetClass.EQUITIES
            or (ASSET_UNIVERSE[s].asset_class == AssetClass.ETFS and s != "ETF_AGG_BOND")
        )
        cash_weight = weights["CASH"]

        breaches: List[str] = []
        derisk_multiplier = 1.0

        if port_vol > client.max_volatility:
            breaches.append(
                f"Volatility {port_vol:.2%} exceeds limit {client.max_volatility:.2%}"
            )
            derisk_multiplier = min(derisk_multiplier, 0.72)

        if current_dd >= client.max_drawdown_limit * 0.85:
            breaches.append(
                f"Drawdown {current_dd:.2%} near/above limit {client.max_drawdown_limit:.2%}"
            )
            derisk_multiplier = min(derisk_multiplier, 0.65)

        if max_single > client.max_single_asset_weight + 1e-3:
            breaches.append(
                f"Single asset concentration {max_single:.2%} > {client.max_single_asset_weight:.2%}"
            )

        if equity_exposure > client.max_equity_weight + 1e-3:
            breaches.append(
                f"Equity exposure {equity_exposure:.2%} > {client.max_equity_weight:.2%}"
            )

        if cash_weight < client.min_cash_weight - 1e-3:
            breaches.append(
                f"Cash buffer {cash_weight:.2%} < {client.min_cash_weight:.2%}"
            )

        requires_derisking = len(breaches) > 0
        # Dynamic numeric risk score scaled 1..100
        dynamic_risk_score = float(
            np.clip(
                (port_vol / 0.25) * 70.0 + equity_exposure * 25.0 + current_dd * 30.0,
                5.0,
                99.0,
            )
        )

        assessment = RiskAssessment(
            client_id=client.client_id,
            month=market.month,
            portfolio_value=round(total_value, 2),
            portfolio_volatility=round(port_vol, 6),
            concentration_hhi=round(hhi, 4),
            max_single_weight=round(max_single, 4),
            equity_exposure=round(equity_exposure, 4),
            cash_weight=round(cash_weight, 4),
            current_drawdown=round(current_dd, 4),
            max_drawdown_seen=round(new_max_dd, 4),
            risk_score=round(dynamic_risk_score, 2),
            breaches=breaches,
            requires_derisking=requires_derisking,
        )

        status = AgentStatus.WARNING if requires_derisking else AgentStatus.COMPLETED
        log = self.make_log(
            summary=(
                f"{client.client_id} M{market.month}: Vol={port_vol:.1%}, "
                f"DD={current_dd:.1%}, Eq={equity_exposure:.1%}"
                + (f" [DE-RISK: {'; '.join(breaches)}]" if breaches else "")
            ),
            status=status,
            client_id=client.client_id,
            month=market.month,
            details={
                "portfolio_volatility": assessment.portfolio_volatility,
                "current_drawdown": assessment.current_drawdown,
                "derisk_multiplier": derisk_multiplier,
                "breaches": breaches,
            },
        )
        return assessment, new_peak, new_max_dd, derisk_multiplier, log
