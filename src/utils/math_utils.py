"""Financial and numerical helper utilities."""

from typing import Dict, Iterable, List
import numpy as np


def normalize_weights(weights: Dict[str, float], tolerance: float = 1e-6) -> Dict[str, float]:
    """Normalize non-negative weights so they sum cleanly to 1.0."""
    cleaned = {k: max(0.0, float(v)) for k, v in weights.items()}
    total = sum(cleaned.values())
    if total <= tolerance:
        raise ValueError("Cannot normalize zero-sum weights.")
    return {k: v / total for k, v in cleaned.items()}


def compute_hhi(weights: Iterable[float]) -> float:
    """Compute Herfindahl-Hirschman Index (concentration metric in [0, 1])."""
    arr = np.asarray(list(weights), dtype=float)
    if arr.size == 0:
        return 0.0
    return float(np.sum(np.square(arr)))


def annualize_return(monthly_returns: List[float]) -> float:
    """Compute annualized geometric return from monthly return series."""
    if not monthly_returns:
        return 0.0
    arr = np.asarray(monthly_returns, dtype=float)
    compounded = float(np.prod(1.0 + arr))
    if compounded <= 0.0:
        return -1.0
    return float(compounded ** (12.0 / len(arr)) - 1.0)


def annualize_volatility(monthly_returns: List[float]) -> float:
    """Compute annualized sample volatility from monthly returns."""
    if len(monthly_returns) < 2:
        return 0.0
    arr = np.asarray(monthly_returns, dtype=float)
    return float(np.std(arr, ddof=1) * np.sqrt(12.0))


def compute_sharpe_ratio(monthly_returns: List[float], risk_free_annual: float = 0.04) -> float:
    """Compute annualized Sharpe ratio using monthly return series."""
    if len(monthly_returns) < 2:
        return 0.0
    ann_ret = annualize_return(monthly_returns)
    ann_vol = annualize_volatility(monthly_returns)
    if ann_vol < 1e-9:
        return 0.0
    return float((ann_ret - risk_free_annual) / ann_vol)


def compute_max_drawdown(values: List[float]) -> float:
    """Compute maximum peak-to-trough drawdown (positive fraction in [0, 1])."""
    if len(values) < 2:
        return 0.0
    arr = np.asarray(values, dtype=float)
    peaks = np.maximum.accumulate(arr)
    drawdowns = np.where(peaks > 0, (peaks - arr) / peaks, 0.0)
    return float(np.max(drawdowns))
