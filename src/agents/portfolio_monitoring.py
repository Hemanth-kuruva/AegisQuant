"""Portfolio Monitoring Agent: detects drift, risk alerts, and rebalance triggers."""

from typing import Dict, List, Tuple

from src.agents.base import BaseAgent
from src.core.config import get_settings
from src.models.domain import AgentDecisionLog, ClientProfile, RiskAssessment
from src.models.enums import AgentStatus
from src.portfolio.rebalancer import compute_portfolio_valuation
from src.simulation.market_data import ASSET_ORDER


class PortfolioMonitoringAgent(BaseAgent):
    agent_name = "PortfolioMonitoringAgent"
    role = "Continuous Drift & Rebalance Trigger Controller"
    responsibilities = [
        "Monitor current portfolio weights versus target allocation",
        "Detect threshold drift, withdrawal liquidity gaps, and risk breaches",
        "Trigger compliant rebalancing when drift or risk conditions warrant",
    ]

    def evaluate_rebalance_need(
        self,
        client: ClientProfile,
        holdings: Dict[str, float],
        cash_balance: float,
        prices: Dict[str, float],
        target_weights: Dict[str, float],
        risk: RiskAssessment,
        month: int,
        withdrawal_shortfall: float = 0.0,
    ) -> Tuple[bool, List[str], float, AgentDecisionLog]:
        """Return (should_rebalance, reasons, max_drift, log)."""
        settings = get_settings()
        drift_threshold = settings.rebalance_drift_threshold

        _, current_weights = compute_portfolio_valuation(holdings, cash_balance, prices)
        reasons: List[str] = []
        max_drift = 0.0

        if month == 0 or not target_weights or sum(target_weights.values()) < 0.5:
            reasons.append("Initial portfolio deployment")
        else:
            for sym in ASSET_ORDER:
                drift = abs(current_weights.get(sym, 0.0) - target_weights.get(sym, 0.0))
                if drift > max_drift:
                    max_drift = drift
            if max_drift >= drift_threshold:
                reasons.append(f"Allocation drift {max_drift:.2%} >= {drift_threshold:.2%}")

        if risk.requires_derisking:
            reasons.append(f"Risk alert: {'; '.join(risk.breaches)}")

        if withdrawal_shortfall > 0.0:
            reasons.append(f"Cash shortfall ${withdrawal_shortfall:,.2f} requires liquidation")

        # Check if any restricted asset is held (e.g., if mandate changed)
        for sym, qty in holdings.items():
            if qty > 1e-8 and sym in client.restricted_assets:
                reasons.append(f"Restricted asset {sym} held and must be divested")

        should_rebalance = len(reasons) > 0
        log = self.make_log(
            summary=(
                f"{client.client_id} M{month}: drift={max_drift:.2%}, "
                f"rebalance={'YES' if should_rebalance else 'NO'}"
                + (f" ({'; '.join(reasons)})" if reasons else "")
            ),
            status=AgentStatus.WARNING if risk.requires_derisking else AgentStatus.COMPLETED,
            client_id=client.client_id,
            month=month,
            details={"max_drift": round(max_drift, 4), "should_rebalance": should_rebalance, "reasons": reasons},
        )
        return should_rebalance, reasons, max_drift, log
