"""Client Profiling Agent: validates suitability profiles and derives quantitative constraints."""

from typing import Tuple

from src.agents.base import BaseAgent
from src.core.exceptions import InvalidClientProfileError
from src.models.domain import AgentDecisionLog, ClientProfile
from src.models.enums import AgentStatus, LiquidityNeed, RiskCategory
from src.simulation.market_data import ASSET_UNIVERSE


class ClientProfilingAgent(BaseAgent):
    agent_name = "ClientProfilingAgent"
    role = "Suitability & Investor Constraint Analyst"
    responsibilities = [
        "Validate client financial objectives, horizon, and liquidity needs",
        "Determine risk category, risk score, and quantitative risk limits",
        "Maintain suitability profiles and restriction enforcement",
    ]

    def validate_and_enrich_profile(
        self, client: ClientProfile, month: int = 0
    ) -> Tuple[ClientProfile, AgentDecisionLog]:
        """Verify profile integrity and ensure quantitative risk bounds match risk category."""
        if not client.client_id or not client.name.strip():
            raise InvalidClientProfileError("Client ID and name must be non-empty.")
        if client.initial_capital <= 0:
            raise InvalidClientProfileError(f"Client {client.client_id} initial_capital must be > 0.")
        if client.investment_horizon_years < 1:
            raise InvalidClientProfileError(f"Client {client.client_id} horizon must be >= 1 year.")
        if not (0.0 < client.max_volatility <= 0.60):
            raise InvalidClientProfileError(f"Client {client.client_id} invalid max_volatility.")
        if not (0.0 < client.max_single_asset_weight <= 1.0):
            raise InvalidClientProfileError(f"Client {client.client_id} invalid max_single_asset_weight.")
        if client.min_cash_weight < 0.0 or client.min_cash_weight >= 0.95:
            raise InvalidClientProfileError(f"Client {client.client_id} invalid min_cash_weight.")

        for sym in client.restricted_assets:
            if sym not in ASSET_UNIVERSE:
                raise InvalidClientProfileError(
                    f"Client {client.client_id} lists unknown restricted asset '{sym}'."
                )

        # Cross-check risk category vs risk score consistency
        expected_score_ranges = {
            RiskCategory.CONSERVATIVE: (10, 40),
            RiskCategory.MODERATE: (35, 70),
            RiskCategory.AGGRESSIVE: (65, 98),
        }
        low, high = expected_score_ranges[client.risk_category]
        if not (low <= client.risk_score <= high):
            raise InvalidClientProfileError(
                f"Client {client.client_id} risk_score {client.risk_score} inconsistent with {client.risk_category.value}."
            )

        # Ensure liquidity minimum cash requirement is strictly respected
        min_liq_cash = {
            LiquidityNeed.HIGH: 0.12,
            LiquidityNeed.MEDIUM: 0.06,
            LiquidityNeed.LOW: 0.02,
        }[client.liquidity_needs]
        if client.min_cash_weight < min_liq_cash:
            client = client.model_copy(update={"min_cash_weight": min_liq_cash})

        log = self.make_log(
            summary=(
                f"Verified suitability for {client.client_id} ({client.risk_category.value}, "
                f"score={client.risk_score}, max_vol={client.max_volatility:.0%}, "
                f"restrictions={len(client.restricted_assets)})"
            ),
            status=AgentStatus.COMPLETED,
            client_id=client.client_id,
            month=month,
            details={
                "risk_category": client.risk_category.value,
                "risk_score": client.risk_score,
                "esg_only": client.esg_only,
                "restricted_assets": client.restricted_assets,
            },
        )
        return client, log
