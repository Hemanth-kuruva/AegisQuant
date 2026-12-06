"""Modern Portfolio Theory (MPT) optimizer with compliance-safe fallback."""

from typing import Dict, List, Tuple
import numpy as np
from scipy.optimize import minimize

from src.core.config import get_settings
from src.core.exceptions import OptimizationError
from src.models.domain import AllocationTarget, ClientProfile, MarketSnapshot
from src.models.enums import AssetClass, MarketRegime, RiskCategory
from src.simulation.market_data import ASSET_UNIVERSE


RISK_AVERSION_BY_CATEGORY: Dict[RiskCategory, float] = {
    RiskCategory.CONSERVATIVE: 8.5,
    RiskCategory.MODERATE: 3.5,
    RiskCategory.AGGRESSIVE: 1.3,
}


def is_asset_suitable_for_client(client: ClientProfile, symbol: str) -> Tuple[bool, str]:
    """Determine whether an asset is permissible for a client's profile & restrictions."""
    if symbol not in ASSET_UNIVERSE:
        return False, f"Unknown asset symbol '{symbol}'"
    if symbol == "CASH":
        return True, "Cash reserve is always eligible"
    if symbol in client.restricted_assets:
        return False, f"Asset '{symbol}' is explicitly restricted for client {client.client_id}"

    asset = ASSET_UNIVERSE[symbol]
    if client.esg_only and not asset.esg_compliant:
        return False, f"Asset '{symbol}' is non-ESG and client requires ESG-only assets"
    if client.risk_category == RiskCategory.CONSERVATIVE and asset.risk_tier >= 5:
        return False, f"Asset '{symbol}' (risk_tier={asset.risk_tier}) is unsuitable for conservative profile"
    if (
        client.risk_category == RiskCategory.MODERATE
        and client.investment_horizon_years <= 3
        and asset.risk_tier >= 5
    ):
        return False, f"Asset '{symbol}' (risk_tier={asset.risk_tier}) is unsuitable for short-horizon moderate profile"
    return True, "Eligible"


class MPTOptimizer:
    """Mean-Variance / Risk-Adjusted Portfolio Optimizer using SciPy SLSQP."""

    def __init__(self, risk_free_rate: float | None = None) -> None:
        settings = get_settings()
        self.risk_free_rate = (
            settings.risk_free_rate_annual if risk_free_rate is None else risk_free_rate
        )
        self.tolerance = settings.weight_sum_tolerance

    def optimize(
        self,
        client: ClientProfile,
        market: MarketSnapshot,
        derisk_multiplier: float = 1.0,
        force_fail_for_test: bool = False,
    ) -> AllocationTarget:
        """Compute optimal target weights for a client given current market conditions."""
        asset_order = market.asset_order
        n = len(asset_order)
        mu = np.array([market.expected_annual_returns[s] for s in asset_order], dtype=float)
        cov = np.array(market.covariance_matrix, dtype=float)

        # Regime-aware defensive tilt
        regime_equity_scale = {
            MarketRegime.BULLISH: 1.0,
            MarketRegime.SIDEWAYS: 0.90,
            MarketRegime.VOLATILE: 0.78,
            MarketRegime.BEARISH: 0.65,
            MarketRegime.MIXED: 0.92,
        }.get(market.regime, 0.90)

        effective_max_equity = min(
            client.max_equity_weight,
            client.max_equity_weight * regime_equity_scale * derisk_multiplier,
        )
        effective_max_equity = max(0.0, min(1.0 - client.min_cash_weight, effective_max_equity))
        effective_max_vol = max(0.02, client.max_volatility * derisk_multiplier)

        eligible_mask = np.array(
            [is_asset_suitable_for_client(client, sym)[0] for sym in asset_order],
            dtype=bool,
        )
        equity_indices = [
            i
            for i, sym in enumerate(asset_order)
            if ASSET_UNIVERSE[sym].asset_class == AssetClass.EQUITIES
            or (
                ASSET_UNIVERSE[sym].asset_class == AssetClass.ETFS
                and sym != "ETF_AGG_BOND"
            )
        ]

        try:
            if force_fail_for_test:
                raise OptimizationError("Simulated optimization failure triggered")

            bounds: List[Tuple[float, float]] = []
            for i, sym in enumerate(asset_order):
                if not eligible_mask[i]:
                    bounds.append((0.0, 0.0))
                elif sym == "CASH":
                    bounds.append((client.min_cash_weight, 1.0))
                else:
                    bounds.append((0.0, client.max_single_asset_weight))

            # Initial feasible guess: safe fallback weights
            x0 = self._build_safe_fallback_vector(
                client, asset_order, eligible_mask, equity_indices, effective_max_equity
            )

            risk_aversion = RISK_AVERSION_BY_CATEGORY[client.risk_category]
            if market.regime == MarketRegime.BEARISH:
                risk_aversion *= 1.5
            elif market.regime == MarketRegime.VOLATILE:
                risk_aversion *= 1.35

            def objective(w: np.ndarray) -> float:
                port_ret = float(w @ mu)
                port_var = float(w @ cov @ w)
                # Mean-variance utility with slight L2 regularization for diversification
                diversification_penalty = 0.02 * float(np.sum(np.square(w)))
                return -(port_ret - 0.5 * risk_aversion * port_var - diversification_penalty)

            constraints = [
                {"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)},
                {
                    "type": "ineq",
                    "fun": lambda w: effective_max_equity - float(np.sum(w[equity_indices])),
                },
                {
                    "type": "ineq",
                    "fun": lambda w: (effective_max_vol ** 2) - float(w @ cov @ w),
                },
            ]

            res = minimize(
                objective,
                x0,
                method="SLSQP",
                bounds=bounds,
                constraints=constraints,
                options={"maxiter": 200, "ftol": 1e-8, "disp": False},
            )

            if not res.success or np.any(np.isnan(res.x)):
                raise OptimizationError(f"SLSQP failed to converge: {res.message}")

            w_opt = self._clean_and_verify_weights(
                res.x,
                client,
                asset_order,
                eligible_mask,
                equity_indices,
                effective_max_equity,
                effective_max_vol,
                cov,
            )

            port_ret = float(w_opt @ mu)
            port_vol = float(np.sqrt(max(0.0, w_opt @ cov @ w_opt)))
            sharpe = (
                (port_ret - self.risk_free_rate) / port_vol if port_vol > 1e-8 else 0.0
            )
            weights_dict = {sym: round(float(w_opt[i]), 6) for i, sym in enumerate(asset_order)}
            # Adjust CASH for rounding error so sum == 1.0 exactly
            cash_idx = asset_order.index("CASH")
            rounding_diff = 1.0 - sum(weights_dict.values())
            weights_dict["CASH"] = max(client.min_cash_weight, weights_dict["CASH"] + rounding_diff)
            # Re-normalize tiny discrepancy
            total_w = sum(weights_dict.values())
            weights_dict = {k: v / total_w for k, v in weights_dict.items()}

            return AllocationTarget(
                client_id=client.client_id,
                month=market.month,
                weights=weights_dict,
                expected_return=port_ret,
                expected_volatility=port_vol,
                sharpe_ratio=sharpe,
                optimization_method="MPT_SLSQP",
                fallback_used=False,
                rationale=(
                    f"MPT optimization under {market.regime.value} regime "
                    f"(risk_aversion={risk_aversion:.2f}, max_eq={effective_max_equity:.2f})"
                ),
            )

        except Exception as exc:
            # Safe, deterministic, compliance-guaranteed fallback
            w_fb = self._build_safe_fallback_vector(
                client, asset_order, eligible_mask, equity_indices, effective_max_equity
            )
            port_ret = float(w_fb @ mu)
            port_vol = float(np.sqrt(max(0.0, w_fb @ cov @ w_fb)))
            sharpe = (
                (port_ret - self.risk_free_rate) / port_vol if port_vol > 1e-8 else 0.0
            )
            weights_dict = {sym: float(w_fb[i]) for i, sym in enumerate(asset_order)}
            return AllocationTarget(
                client_id=client.client_id,
                month=market.month,
                weights=weights_dict,
                expected_return=port_ret,
                expected_volatility=port_vol,
                sharpe_ratio=sharpe,
                optimization_method="COMPLIANT_SAFE_FALLBACK",
                fallback_used=True,
                rationale=f"Fallback defensive allocation triggered ({exc})",
            )

    def _clean_and_verify_weights(
        self,
        raw_w: np.ndarray,
        client: ClientProfile,
        asset_order: List[str],
        eligible_mask: np.ndarray,
        equity_indices: List[int],
        effective_max_equity: float,
        effective_max_vol: float,
        cov: np.ndarray,
    ) -> np.ndarray:
        w = np.where(eligible_mask, np.maximum(0.0, raw_w), 0.0)
        total = float(np.sum(w))
        if total <= self.tolerance:
            raise OptimizationError("Zero-sum weight vector returned by solver.")
        w = w / total

        cash_idx = asset_order.index("CASH")
        if w[cash_idx] < client.min_cash_weight - 1e-4:
            raise OptimizationError("Minimum cash weight violated by solver output.")

        for i, sym in enumerate(asset_order):
            if sym != "CASH" and w[i] > client.max_single_asset_weight + 1e-4:
                raise OptimizationError(f"Single asset cap exceeded for {sym}.")

        if float(np.sum(w[equity_indices])) > effective_max_equity + 1e-3:
            raise OptimizationError("Equity exposure limit exceeded by solver output.")

        vol = float(np.sqrt(max(0.0, w @ cov @ w)))
        if vol > effective_max_vol + 2e-3:
            raise OptimizationError(f"Volatility cap exceeded ({vol:.4f} > {effective_max_vol:.4f}).")

        if abs(float(np.sum(w)) - 1.0) > self.tolerance:
            raise OptimizationError("Weight sum tolerance violated.")
        return w

    def _build_safe_fallback_vector(
        self,
        client: ClientProfile,
        asset_order: List[str],
        eligible_mask: np.ndarray,
        equity_indices: List[int],
        effective_max_equity: float,
    ) -> np.ndarray:
        """Construct a guaranteed-compliant conservative/balanced fallback weight vector."""
        n = len(asset_order)
        w = np.zeros(n, dtype=float)
        cash_idx = asset_order.index("CASH")

        # Keep extra cash buffer for safety
        cash_weight = max(client.min_cash_weight, 0.15 if client.risk_category == RiskCategory.CONSERVATIVE else 0.10)
        cash_weight = min(1.0, cash_weight)
        w[cash_idx] = cash_weight
        remaining = 1.0 - cash_weight

        # Allocate low-risk eligible bonds first
        bond_candidates = [
            sym
            for sym in ("BD_TREASURY_SHORT", "ETF_AGG_BOND", "BD_CORP_IG", "BD_TREASURY_LONG")
            if sym in asset_order and eligible_mask[asset_order.index(sym)]
        ]
        # Modest core equity sleeve if allowed
        eq_candidates = [
            sym
            for sym in ("ETF_SP500", "EQ_US_VALUE", "ETF_GREEN_TECH")
            if sym in asset_order and eligible_mask[asset_order.index(sym)]
        ]

        target_eq = min(remaining * 0.45, effective_max_equity) if eq_candidates else 0.0
        if client.risk_category == RiskCategory.CONSERVATIVE:
            target_eq = min(target_eq, 0.20)
        elif client.risk_category == RiskCategory.MODERATE:
            target_eq = min(target_eq, 0.45)

        if eq_candidates and target_eq > 0:
            per_eq = min(client.max_single_asset_weight, target_eq / len(eq_candidates))
            for sym in eq_candidates:
                w[asset_order.index(sym)] = per_eq

        used_eq = float(np.sum(w[equity_indices]))
        bond_budget = max(0.0, 1.0 - w[cash_idx] - used_eq)
        if bond_candidates and bond_budget > 0:
            per_bond = min(client.max_single_asset_weight, bond_budget / len(bond_candidates))
            for sym in bond_candidates:
                w[asset_order.index(sym)] = per_bond

        # Put any residual unallocated weight into CASH (always compliant)
        residual = max(0.0, 1.0 - float(np.sum(w)))
        w[cash_idx] += residual
        w = w / float(np.sum(w))
        return w
