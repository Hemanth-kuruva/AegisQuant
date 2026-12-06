"""Portfolio analytics calculator for dashboard, per-client metrics, and benchmarks."""

from typing import Dict, List
import numpy as np

from src.models.enums import AssetClass
from src.simulation.market_data import ASSET_UNIVERSE
from src.utils.math_utils import (
    annualize_return,
    annualize_volatility,
    compute_hhi,
    compute_max_drawdown,
    compute_sharpe_ratio,
)


def aggregate_weights_by_class(weights: Dict[str, float]) -> Dict[str, float]:
    """Group individual symbol weights into the 4 core asset classes."""
    grouped = {
        AssetClass.EQUITIES.value: 0.0,
        AssetClass.BONDS.value: 0.0,
        AssetClass.ETFS.value: 0.0,
        AssetClass.CASH.value: 0.0,
    }
    for sym, w in weights.items():
        if sym in ASSET_UNIVERSE:
            cls = ASSET_UNIVERSE[sym].asset_class.value
            grouped[cls] += float(w)
    return {k: round(v, 6) for k, v in grouped.items()}


def compute_client_performance_metrics(
    values: List[float],
    monthly_returns: List[float],
    weights: Dict[str, float],
    risk_free_annual: float = 0.04,
) -> Dict[str, float]:
    """Compute return, volatility, Sharpe ratio, drawdown, and diversification HHI."""
    if not values:
        return {
            "total_return_pct": 0.0,
            "annualized_return": 0.0,
            "annualized_volatility": 0.0,
            "sharpe_ratio": 0.0,
            "max_drawdown_pct": 0.0,
            "diversification_score": 0.0,
        }

    total_ret = ((values[-1] / values[0]) - 1.0) * 100.0 if values[0] > 0 else 0.0
    ann_ret = annualize_return(monthly_returns)
    ann_vol = annualize_volatility(monthly_returns)
    sharpe = compute_sharpe_ratio(monthly_returns, risk_free_annual)
    max_dd = compute_max_drawdown(values) * 100.0
    hhi = compute_hhi(weights.values())
    diversification = max(0.0, min(1.0, 1.0 - hhi))

    return {
        "total_return_pct": round(total_ret, 4),
        "annualized_return": round(ann_ret, 6),
        "annualized_volatility": round(ann_vol, 6),
        "sharpe_ratio": round(sharpe, 4),
        "max_drawdown_pct": round(max_dd, 4),
        "diversification_score": round(diversification, 4),
    }
