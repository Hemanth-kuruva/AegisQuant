"""Synthetic correlated multi-asset market simulator.

NOTE: All market data produced here is synthetic for simulation and testing purposes
and does not represent actual historical or future market performance.
"""

from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

from src.core.exceptions import MarketDataError
from src.models.domain import AssetDefinition
from src.models.enums import AssetClass, MarketRegime


ASSET_UNIVERSE: Dict[str, AssetDefinition] = {
    "EQ_US_TECH": AssetDefinition(
        symbol="EQ_US_TECH",
        name="US Large-Cap Tech Equity",
        asset_class=AssetClass.EQUITIES,
        sector="technology",
        annual_expected_return=0.125,
        annual_volatility=0.22,
        initial_price=180.0,
        risk_tier=4,
        esg_compliant=True,
        liquidity_score=0.98,
    ),
    "EQ_US_VALUE": AssetDefinition(
        symbol="EQ_US_VALUE",
        name="US Large-Cap Value Equity",
        asset_class=AssetClass.EQUITIES,
        sector="financials_industrials",
        annual_expected_return=0.095,
        annual_volatility=0.15,
        initial_price=120.0,
        risk_tier=3,
        esg_compliant=True,
        liquidity_score=0.98,
    ),
    "EQ_INTL_DEV": AssetDefinition(
        symbol="EQ_INTL_DEV",
        name="International Developed Equity",
        asset_class=AssetClass.EQUITIES,
        sector="global_developed",
        annual_expected_return=0.088,
        annual_volatility=0.165,
        initial_price=95.0,
        risk_tier=3,
        esg_compliant=True,
        liquidity_score=0.95,
    ),
    "EQ_EMERGING": AssetDefinition(
        symbol="EQ_EMERGING",
        name="Emerging Markets Equity",
        asset_class=AssetClass.EQUITIES,
        sector="emerging_markets",
        annual_expected_return=0.115,
        annual_volatility=0.25,
        initial_price=65.0,
        risk_tier=5,
        esg_compliant=True,
        liquidity_score=0.88,
    ),
    "EQ_ENERGY": AssetDefinition(
        symbol="EQ_ENERGY",
        name="Global Energy & Fossil Equity",
        asset_class=AssetClass.EQUITIES,
        sector="fossil_fuel",
        annual_expected_return=0.090,
        annual_volatility=0.23,
        initial_price=85.0,
        risk_tier=4,
        esg_compliant=False,
        liquidity_score=0.94,
    ),
    "BD_TREASURY_SHORT": AssetDefinition(
        symbol="BD_TREASURY_SHORT",
        name="Short-Term Sovereign Treasury",
        asset_class=AssetClass.BONDS,
        sector="government_short",
        annual_expected_return=0.045,
        annual_volatility=0.025,
        initial_price=100.0,
        risk_tier=1,
        esg_compliant=True,
        liquidity_score=0.99,
    ),
    "BD_TREASURY_LONG": AssetDefinition(
        symbol="BD_TREASURY_LONG",
        name="Long-Term Sovereign Treasury",
        asset_class=AssetClass.BONDS,
        sector="government_long",
        annual_expected_return=0.052,
        annual_volatility=0.085,
        initial_price=105.0,
        risk_tier=2,
        esg_compliant=True,
        liquidity_score=0.97,
    ),
    "BD_CORP_IG": AssetDefinition(
        symbol="BD_CORP_IG",
        name="Investment-Grade Corporate Bond",
        asset_class=AssetClass.BONDS,
        sector="corporate_ig",
        annual_expected_return=0.060,
        annual_volatility=0.055,
        initial_price=102.0,
        risk_tier=2,
        esg_compliant=True,
        liquidity_score=0.94,
    ),
    "BD_HIGH_YIELD": AssetDefinition(
        symbol="BD_HIGH_YIELD",
        name="High-Yield Corporate Credit",
        asset_class=AssetClass.BONDS,
        sector="corporate_hy",
        annual_expected_return=0.078,
        annual_volatility=0.115,
        initial_price=92.0,
        risk_tier=5,
        esg_compliant=True,
        liquidity_score=0.85,
    ),
    "ETF_SP500": AssetDefinition(
        symbol="ETF_SP500",
        name="Core Broad Equity Index ETF",
        asset_class=AssetClass.ETFS,
        sector="broad_equity",
        annual_expected_return=0.105,
        annual_volatility=0.16,
        initial_price=450.0,
        risk_tier=3,
        esg_compliant=True,
        liquidity_score=0.99,
    ),
    "ETF_AGG_BOND": AssetDefinition(
        symbol="ETF_AGG_BOND",
        name="Core Aggregate Bond ETF",
        asset_class=AssetClass.ETFS,
        sector="aggregate_bond",
        annual_expected_return=0.050,
        annual_volatility=0.045,
        initial_price=98.0,
        risk_tier=1,
        esg_compliant=True,
        liquidity_score=0.99,
    ),
    "ETF_GREEN_TECH": AssetDefinition(
        symbol="ETF_GREEN_TECH",
        name="Clean Energy & ESG Thematic ETF",
        asset_class=AssetClass.ETFS,
        sector="clean_energy",
        annual_expected_return=0.110,
        annual_volatility=0.20,
        initial_price=74.0,
        risk_tier=4,
        esg_compliant=True,
        liquidity_score=0.93,
    ),
    "ETF_REIT": AssetDefinition(
        symbol="ETF_REIT",
        name="Commercial & Residential REIT ETF",
        asset_class=AssetClass.ETFS,
        sector="real_estate",
        annual_expected_return=0.082,
        annual_volatility=0.145,
        initial_price=88.0,
        risk_tier=3,
        esg_compliant=True,
        liquidity_score=0.92,
    ),
    "CASH": AssetDefinition(
        symbol="CASH",
        name="Money Market Cash Reserve",
        asset_class=AssetClass.CASH,
        sector="cash",
        annual_expected_return=0.040,
        annual_volatility=0.001,
        initial_price=1.0,
        risk_tier=1,
        esg_compliant=True,
        liquidity_score=1.0,
    ),
}

ASSET_ORDER: List[str] = list(ASSET_UNIVERSE.keys())


def _build_correlation_matrix(asset_order: List[str]) -> np.ndarray:
    """Construct a positive-definite cross-asset correlation matrix."""
    n = len(asset_order)
    corr = np.eye(n)
    for i, sym_i in enumerate(asset_order):
        cls_i = ASSET_UNIVERSE[sym_i].asset_class
        for j in range(i + 1, n):
            sym_j = asset_order[j]
            cls_j = ASSET_UNIVERSE[sym_j].asset_class

            if sym_i == "CASH" or sym_j == "CASH":
                val = 0.0
            elif cls_i == AssetClass.EQUITIES and cls_j == AssetClass.EQUITIES:
                val = 0.72
            elif cls_i == AssetClass.BONDS and cls_j == AssetClass.BONDS:
                val = 0.55
            elif (cls_i == AssetClass.EQUITIES and cls_j == AssetClass.ETFS) or (
                cls_i == AssetClass.ETFS and cls_j == AssetClass.EQUITIES
            ):
                etf_sym = sym_j if cls_j == AssetClass.ETFS else sym_i
                val = 0.15 if etf_sym == "ETF_AGG_BOND" else 0.78
            elif (cls_i == AssetClass.BONDS and cls_j == AssetClass.ETFS) or (
                cls_i == AssetClass.ETFS and cls_j == AssetClass.BONDS
            ):
                etf_sym = sym_j if cls_j == AssetClass.ETFS else sym_i
                val = 0.80 if etf_sym == "ETF_AGG_BOND" else 0.18
            elif cls_i == AssetClass.ETFS and cls_j == AssetClass.ETFS:
                if "ETF_AGG_BOND" in (sym_i, sym_j):
                    val = 0.20
                else:
                    val = 0.70
            else:
                # Equities vs Bonds: mild negative-to-low correlation
                val = -0.15 if "TREASURY" in sym_i or "TREASURY" in sym_j else 0.20

            corr[i, j] = val
            corr[j, i] = val

    # Ensure strict positive definiteness
    eigvals, eigvecs = np.linalg.eigh(corr)
    eigvals = np.maximum(eigvals, 1e-4)
    psd = eigvecs @ np.diag(eigvals) @ eigvecs.T
    d = np.sqrt(np.diag(psd))
    psd = psd / np.outer(d, d)
    np.fill_diagonal(psd, 1.0)
    return psd


CORRELATION_MATRIX = _build_correlation_matrix(ASSET_ORDER)


REGIME_PARAMETERS: Dict[MarketRegime, Dict[str, float]] = {
    MarketRegime.BULLISH: {"eq_drift_adj": 0.035, "bd_drift_adj": 0.004, "vol_mult": 0.85},
    MarketRegime.BEARISH: {"eq_drift_adj": -0.28, "bd_drift_adj": 0.015, "vol_mult": 1.35},
    MarketRegime.VOLATILE: {"eq_drift_adj": -0.08, "bd_drift_adj": 0.00, "vol_mult": 1.75},
    MarketRegime.SIDEWAYS: {"eq_drift_adj": -0.06, "bd_drift_adj": 0.002, "vol_mult": 0.80},
    MarketRegime.MIXED: {"eq_drift_adj": 0.0, "bd_drift_adj": 0.0, "vol_mult": 1.0},
}


class MarketDataGenerator:
    """Reproducible synthetic market path generator across 4 asset classes and regimes."""

    def __init__(
        self,
        seed: int = 42,
        horizon_months: int = 24,
        regime: MarketRegime = MarketRegime.MIXED,
        lookback_months: int = 12,
    ) -> None:
        self.seed = seed
        self.horizon_months = horizon_months
        self.regime = regime
        self.lookback_months = lookback_months
        self.rng = np.random.default_rng(seed)

        self.prices_df, self.returns_df, self.regimes_by_month = self._generate()

    def _regime_for_month(self, month_idx: int) -> MarketRegime:
        """Determine market regime at a given simulation month (1..horizon)."""
        if self.regime != MarketRegime.MIXED:
            return self.regime
        # Realistic cycle across 24 months: Bullish -> Volatile -> Bearish -> Sideways -> Recovery
        cycle_pos = month_idx % 24
        if 1 <= cycle_pos <= 6:
            return MarketRegime.BULLISH
        if 7 <= cycle_pos <= 11:
            return MarketRegime.VOLATILE
        if 12 <= cycle_pos <= 16:
            return MarketRegime.BEARISH
        if 17 <= cycle_pos <= 20:
            return MarketRegime.SIDEWAYS
        return MarketRegime.BULLISH

    def _generate(self) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[int, MarketRegime]]:
        total_steps = self.lookback_months + self.horizon_months
        n_assets = len(ASSET_ORDER)
        chol = np.linalg.cholesky(CORRELATION_MATRIX)

        prices = np.zeros((total_steps + 1, n_assets), dtype=float)
        returns = np.zeros((total_steps + 1, n_assets), dtype=float)
        prices[0] = [ASSET_UNIVERSE[sym].initial_price for sym in ASSET_ORDER]

        regimes_by_month: Dict[int, MarketRegime] = {}

        for step in range(1, total_steps + 1):
            sim_month = step - self.lookback_months
            active_regime = (
                MarketRegime.BULLISH
                if sim_month <= 0
                else self._regime_for_month(sim_month)
            )
            if sim_month >= 0:
                regimes_by_month[sim_month] = active_regime

            params = REGIME_PARAMETERS[active_regime]
            z = self.rng.standard_normal(n_assets)
            corr_z = chol @ z

            for idx, sym in enumerate(ASSET_ORDER):
                asset = ASSET_UNIVERSE[sym]
                if sym == "CASH":
                    monthly_ret = asset.annual_expected_return / 12.0
                    prices[step, idx] = 1.0  # Cash unit price stays $1.00; yield accrued via cashflow
                    returns[step, idx] = monthly_ret
                    continue

                if asset.asset_class == AssetClass.EQUITIES or (
                    asset.asset_class == AssetClass.ETFS and sym != "ETF_AGG_BOND"
                ):
                    drift_ann = asset.annual_expected_return + params["eq_drift_adj"]
                else:
                    drift_ann = asset.annual_expected_return + params["bd_drift_adj"]

                vol_ann = asset.annual_volatility * params["vol_mult"]
                mu_m = drift_ann / 12.0
                sigma_m = vol_ann / np.sqrt(12.0)

                raw_ret = mu_m - 0.5 * (sigma_m ** 2) + sigma_m * corr_z[idx]
                # Guard against extreme non-physical price collapse below -45% in a single month
                clipped_ret = float(np.clip(np.exp(raw_ret) - 1.0, -0.45, 0.55))
                returns[step, idx] = clipped_ret
                prices[step, idx] = max(0.01, prices[step - 1, idx] * (1.0 + clipped_ret))

        index = list(range(-self.lookback_months, self.horizon_months + 1))
        prices_df = pd.DataFrame(prices, index=index, columns=ASSET_ORDER)
        returns_df = pd.DataFrame(returns, index=index, columns=ASSET_ORDER)
        regimes_by_month[0] = MarketRegime.SIDEWAYS if self.regime == MarketRegime.MIXED else self.regime
        return prices_df, returns_df, regimes_by_month

    def get_prices(self, month: int) -> Dict[str, float]:
        """Return validated asset prices at simulation month."""
        if month not in self.prices_df.index:
            raise MarketDataError(f"Missing market price data for month {month}.")
        row = self.prices_df.loc[month]
        if row.isna().any() or (row <= 0).any():
            raise MarketDataError(f"Corrupted or non-positive prices detected at month {month}.")
        return {sym: float(row[sym]) for sym in ASSET_ORDER}

    def get_monthly_returns(self, month: int) -> Dict[str, float]:
        """Return validated monthly asset returns at simulation month."""
        if month not in self.returns_df.index:
            raise MarketDataError(f"Missing return data for month {month}.")
        row = self.returns_df.loc[month]
        if row.isna().any():
            raise MarketDataError(f"Missing return values detected at month {month}.")
        return {sym: float(row[sym]) for sym in ASSET_ORDER}

    def get_rolling_return_window(self, month: int, window: int = 12) -> pd.DataFrame:
        """Return rolling historical monthly returns up to `month` for estimation."""
        if month not in self.returns_df.index:
            raise MarketDataError(f"Month {month} is outside generated market horizon.")
        subset = self.returns_df.loc[:month].tail(window)
        if subset.empty or subset.isna().any().any():
            raise MarketDataError(f"Insufficient or invalid return window at month {month}.")
        return subset

    def get_regime(self, month: int) -> MarketRegime:
        return self.regimes_by_month.get(month, self.regime)
