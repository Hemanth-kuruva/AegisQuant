"""Individual compliance rule evaluators for fail-closed validation."""

from typing import Dict, List, Optional, Set, Tuple
import numpy as np

from src.models.domain import ClientProfile, MarketSnapshot, ProposedTrade
from src.models.enums import AssetClass, TradeAction
from src.portfolio.optimizer import is_asset_suitable_for_client
from src.simulation.market_data import ASSET_ORDER, ASSET_UNIVERSE


def check_client_validity(
    trade: ProposedTrade,
    client: Optional[ClientProfile],
) -> Tuple[bool, str]:
    if not trade.client_id or client is None:
        return False, f"INV-01: Invalid or unknown client_id '{trade.client_id}'"
    if client.client_id != trade.client_id:
        return False, "INV-10: Cross-client order mismatch detected"
    if client.initial_capital <= 0 or client.max_volatility <= 0:
        return False, f"INV-02: Invalid client risk profile for {client.client_id}"
    return True, "INV-01/INV-10: Valid isolated client account"


def check_asset_and_suitability(
    trade: ProposedTrade,
    client: ClientProfile,
) -> Tuple[bool, str]:
    if trade.symbol not in ASSET_UNIVERSE or trade.symbol == "CASH":
        return False, f"INV-02: Invalid or non-tradable symbol '{trade.symbol}'"

    if trade.action == TradeAction.BUY:
        if trade.symbol in client.restricted_assets:
            return False, f"INV-04: Restricted asset '{trade.symbol}' cannot be purchased"
        suitable, reason = is_asset_suitable_for_client(client, trade.symbol)
        if not suitable:
            return False, f"INV-02: Suitability check failed: {reason}"
    return True, "INV-02/INV-04: Asset suitability & restriction check passed"


def check_duplicate_order(
    trade: ProposedTrade,
    executed_order_ids: Set[str],
) -> Tuple[bool, str]:
    if not trade.order_id:
        return False, "INV-09: Missing order_id"
    if trade.order_id in executed_order_ids:
        return False, f"INV-09: Duplicate order_id '{trade.order_id}' rejected"
    return True, "INV-09: Unique order_id verified"


def check_balance_and_holdings(
    trade: ProposedTrade,
    holdings: Dict[str, float],
    cash_balance: float,
) -> Tuple[bool, str]:
    if trade.quantity <= 0 or trade.price <= 0 or trade.notional_value <= 0:
        return False, "Invalid non-positive quantity, price, or notional"

    if trade.action == TradeAction.BUY:
        total_outflow = trade.notional_value + trade.estimated_cost
        if cash_balance - total_outflow < -1e-6:
            return (
                False,
                f"INV-07: Insufficient cash (${cash_balance:,.2f}) for buy outflow (${total_outflow:,.2f})",
            )
    elif trade.action == TradeAction.SELL:
        owned_qty = float(holdings.get(trade.symbol, 0.0))
        if trade.quantity > owned_qty + 1e-8:
            return (
                False,
                f"INV-08: Insufficient holdings of {trade.symbol} (owned={owned_qty:.6f}, sell={trade.quantity:.6f})",
            )
    return True, "INV-07/INV-08: Cash and holdings sufficiency verified"


def check_post_trade_risk_and_weights(
    trade: ProposedTrade,
    client: ClientProfile,
    holdings: Dict[str, float],
    cash_balance: float,
    prices: Dict[str, float],
    market: Optional[MarketSnapshot],
    weight_tolerance: float,
) -> Tuple[bool, str]:
    """Simulate post-trade portfolio state and enforce concentration, equity, cash, and vol limits."""
    post_holdings = dict(holdings)
    post_cash = float(cash_balance)
    cur_qty = float(post_holdings.get(trade.symbol, 0.0))

    if trade.action == TradeAction.BUY:
        post_holdings[trade.symbol] = cur_qty + trade.quantity
        post_cash -= (trade.notional_value + trade.estimated_cost)
    else:
        post_holdings[trade.symbol] = max(0.0, cur_qty - trade.quantity)
        post_cash += max(0.0, trade.notional_value - trade.estimated_cost)

    if post_cash < -1e-6:
        return False, f"INV-07: Post-trade cash would be negative (${post_cash:,.2f})"
    post_cash = max(0.0, post_cash)

    values: Dict[str, float] = {}
    for sym in ASSET_ORDER:
        if sym == "CASH":
            values[sym] = post_cash
        else:
            p = float(prices.get(sym, 0.0))
            if p <= 0:
                return False, f"Fail-closed: Missing or invalid price for {sym}"
            values[sym] = max(0.0, float(post_holdings.get(sym, 0.0))) * p

    total_val = sum(values.values())
    if total_val <= 1e-6:
        return False, "Fail-closed: Post-trade total portfolio value non-positive"

    weights = {sym: values[sym] / total_val for sym in ASSET_ORDER}
    weight_sum = sum(weights.values())
    if abs(weight_sum - 1.0) > weight_tolerance:
        return False, f"INV-06: Weight sum {weight_sum:.6f} outside tolerance {weight_tolerance}"

    # Check target weights if attached
    if trade.target_weights_after is not None:
        t_sum = sum(trade.target_weights_after.values())
        if abs(t_sum - 1.0) > weight_tolerance:
            return False, f"INV-06: Target weights sum {t_sum:.6f} outside tolerance"

    # When buying, enforce single-asset concentration, equity cap, min cash, and volatility limit
    if trade.action == TradeAction.BUY:
        new_asset_weight = weights[trade.symbol]
        if new_asset_weight > client.max_single_asset_weight + 1e-3:
            return (
                False,
                f"INV-05: Post-trade weight of {trade.symbol} ({new_asset_weight:.2%}) exceeds max single asset cap ({client.max_single_asset_weight:.2%})",
            )

        equity_weight = sum(
            weights[s]
            for s in ASSET_ORDER
            if ASSET_UNIVERSE[s].asset_class == AssetClass.EQUITIES
            or (ASSET_UNIVERSE[s].asset_class == AssetClass.ETFS and s != "ETF_AGG_BOND")
        )
        if equity_weight > client.max_equity_weight + 1e-3:
            return (
                False,
                f"INV-05: Post-trade equity exposure ({equity_weight:.2%}) exceeds client limit ({client.max_equity_weight:.2%})",
            )

        if weights["CASH"] < client.min_cash_weight - 1e-3:
            return (
                False,
                f"INV-05: Post-trade cash reserve ({weights['CASH']:.2%}) below minimum liquidity requirement ({client.min_cash_weight:.2%})",
            )

        if market is not None and len(market.covariance_matrix) == len(ASSET_ORDER):
            cov = np.asarray(market.covariance_matrix, dtype=float)
            w_vec = np.array([weights[s] for s in ASSET_ORDER], dtype=float)
            post_vol = float(np.sqrt(max(0.0, w_vec @ cov @ w_vec)))

            # Compute pre-trade volatility to allow risk-reducing trades even in stress
            pre_values = {
                s: (cash_balance if s == "CASH" else max(0.0, float(holdings.get(s, 0.0))) * float(prices[s]))
                for s in ASSET_ORDER
            }
            pre_tot = max(1e-6, sum(pre_values.values()))
            pre_w = np.array([pre_values[s] / pre_tot for s in ASSET_ORDER], dtype=float)
            pre_vol = float(np.sqrt(max(0.0, pre_w @ cov @ pre_w)))

            if post_vol > client.max_volatility + 5e-3 and post_vol > pre_vol + 1e-4:
                return (
                    False,
                    f"INV-05: Post-trade portfolio volatility ({post_vol:.2%}) exceeds risk limit ({client.max_volatility:.2%})",
                )

    return True, "INV-05/INV-06: Risk limits and weight-sum invariants satisfied"
