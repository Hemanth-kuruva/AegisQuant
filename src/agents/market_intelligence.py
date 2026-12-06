"""Market Intelligence Agent: analyzes rolling returns, volatility, covariance, and regime."""

from typing import Dict, Tuple
import numpy as np

from src.agents.base import BaseAgent
from src.models.domain import AgentDecisionLog, MarketSnapshot
from src.models.enums import AgentStatus, MarketRegime
from src.simulation.market_data import ASSET_ORDER, ASSET_UNIVERSE, MarketDataGenerator


class MarketIntelligenceAgent(BaseAgent):
    agent_name = "MarketIntelligenceAgent"
    role = "Quantitative Market Regime & Covariance Analyst"
    responsibilities = [
        "Analyze historical and simulated rolling return windows",
        "Compute expected returns, annualized volatilities, and PSD covariance matrix",
        "Classify market regime and quantify market stress index",
    ]

    def analyze_market(
        self, market_gen: MarketDataGenerator, month: int
    ) -> Tuple[MarketSnapshot, AgentDecisionLog]:
        """Produce validated MarketSnapshot with shrinkage return/covariance estimates."""
        prices = market_gen.get_prices(month)
        monthly_returns = market_gen.get_monthly_returns(month)
        window_df = market_gen.get_rolling_return_window(month, window=12)

        sample_mean_ann = window_df.mean(axis=0).to_numpy(dtype=float) * 12.0
        baseline_ann = np.array(
            [ASSET_UNIVERSE[s].annual_expected_return for s in ASSET_ORDER], dtype=float
        )

        # James-Stein / Bayesian shrinkage blend (65% structural prior, 35% rolling sample)
        blended_mu = 0.65 * baseline_ann + 0.35 * sample_mean_ann

        # Sample covariance annualized + small diagonal shrinkage for numerical stability
        cov_m = window_df.cov(ddof=1).to_numpy(dtype=float)
        cov_ann = cov_m * 12.0
        cov_ann = 0.85 * cov_ann + 0.15 * np.diag(np.diag(cov_ann))
        # Ensure CASH variance is tiny positive non-zero for solver conditioning
        cash_idx = ASSET_ORDER.index("CASH")
        cov_ann[cash_idx, :] = 0.0
        cov_ann[:, cash_idx] = 0.0
        cov_ann[cash_idx, cash_idx] = 1e-6

        # Eigenvalue floor for strict PSD guarantee
        eigvals, eigvecs = np.linalg.eigh(cov_ann)
        eigvals = np.maximum(eigvals, 1e-6)
        cov_ann = eigvecs @ np.diag(eigvals) @ eigvecs.T

        ann_vols = {
            sym: float(np.sqrt(max(1e-8, cov_ann[i, i])))
            for i, sym in enumerate(ASSET_ORDER)
        }
        expected_returns: Dict[str, float] = {
            sym: float(blended_mu[i]) for i, sym in enumerate(ASSET_ORDER)
        }

        # Detect empirical stress from equity volatility and recent drawdowns
        eq_vols = [ann_vols[s] for s in ("EQ_US_TECH", "EQ_US_VALUE", "ETF_SP500")]
        avg_eq_vol = float(np.mean(eq_vols))
        regime = market_gen.get_regime(month)
        stress_index = float(np.clip((avg_eq_vol / 0.16) * 4.5, 0.5, 10.0))
        if regime == MarketRegime.BEARISH:
            stress_index = min(10.0, stress_index + 2.0)
        elif regime == MarketRegime.VOLATILE:
            stress_index = min(10.0, stress_index + 1.5)

        snapshot = MarketSnapshot(
            month=month,
            regime=regime,
            prices=prices,
            monthly_returns=monthly_returns,
            expected_annual_returns=expected_returns,
            annual_volatilities=ann_vols,
            covariance_matrix=cov_ann.tolist(),
            asset_order=ASSET_ORDER,
            market_stress_index=round(stress_index, 2),
        )

        log = self.make_log(
            summary=(
                f"Month {month}: Regime={regime.value}, Stress={snapshot.market_stress_index}/10, "
                f"SP500_vol={ann_vols['ETF_SP500']:.1%}"
            ),
            status=AgentStatus.COMPLETED,
            month=month,
            details={
                "regime": regime.value,
                "stress_index": snapshot.market_stress_index,
                "sp500_expected_return": round(expected_returns["ETF_SP500"], 4),
            },
        )
        return snapshot, log
