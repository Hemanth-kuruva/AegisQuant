"""Rebalancing logic converting target allocations into sell-first, buy-second trades."""

from typing import Dict, List, Tuple
import uuid

from src.core.config import get_settings
from src.models.domain import AllocationTarget, ClientProfile, ProposedTrade
from src.models.enums import TradeAction
from src.simulation.market_data import ASSET_ORDER


def compute_portfolio_valuation(
    holdings: Dict[str, float],
    cash_balance: float,
    prices: Dict[str, float],
) -> Tuple[float, Dict[str, float]]:
    """Compute total portfolio value and current normalized asset weights."""
    asset_values: Dict[str, float] = {}
    total_assets_val = 0.0
    for sym in ASSET_ORDER:
        if sym == "CASH":
            val = max(0.0, float(cash_balance))
        else:
            qty = max(0.0, float(holdings.get(sym, 0.0)))
            price = float(prices[sym])
            val = qty * price
        asset_values[sym] = val
        total_assets_val += val

    if total_assets_val <= 1e-9:
        weights = {sym: (1.0 if sym == "CASH" else 0.0) for sym in ASSET_ORDER}
        return 0.0, weights

    weights = {sym: asset_values[sym] / total_assets_val for sym in ASSET_ORDER}
    return total_assets_val, weights


def generate_rebalance_trades(
    client: ClientProfile,
    target: AllocationTarget,
    holdings: Dict[str, float],
    cash_balance: float,
    prices: Dict[str, float],
    month: int,
    min_trade_notional: float = 50.0,
) -> List[ProposedTrade]:
    """Generate deterministic sell-first then buy trades toward target weights.

    Accounts for transaction costs so proposed BUY orders never intentionally
    exhaust available cash (projected post-sell cash).
    """
    settings = get_settings()
    cost_rate = settings.transaction_cost_rate

    total_value, current_weights = compute_portfolio_valuation(holdings, cash_balance, prices)
    if total_value <= 0.0:
        return []

    sells: List[ProposedTrade] = []
    buys: List[ProposedTrade] = []

    projected_cash = cash_balance

    # Pass 1: SELL overweight positions (and any restricted held positions)
    for sym in ASSET_ORDER:
        if sym == "CASH":
            continue
        price = float(prices[sym])
        cur_qty = max(0.0, float(holdings.get(sym, 0.0)))
        if cur_qty <= 1e-9:
            continue

        cur_val = cur_qty * price
        target_w = max(0.0, float(target.weights.get(sym, 0.0)))
        target_val = total_value * target_w
        delta_val = target_val - cur_val

        if delta_val < -min_trade_notional:
            sell_notional = min(cur_val, abs(delta_val))
            sell_qty = min(cur_qty, sell_notional / price)
            actual_notional = sell_qty * price
            est_cost = actual_notional * cost_rate
            if sell_qty > 1e-8 and actual_notional >= min_trade_notional:
                projected_cash += max(0.0, actual_notional - est_cost)
                sells.append(
                    ProposedTrade(
                        order_id=f"ORD-{client.client_id}-M{month:02d}-{sym}-S-{uuid.uuid4().hex[:8]}",
                        client_id=client.client_id,
                        month=month,
                        symbol=sym,
                        action=TradeAction.SELL,
                        quantity=round(sell_qty, 8),
                        price=price,
                        notional_value=round(actual_notional, 6),
                        estimated_cost=round(est_cost, 6),
                        reason=f"Rebalance trim overweight {sym} ({current_weights[sym]:.2%} -> {target_w:.2%})",
                        is_rebalance=True,
                        target_weights_after=target.weights,
                    )
                )

    # Keep minimum cash reserve untouched
    min_cash_dollars = total_value * client.min_cash_weight
    spendable_cash = max(0.0, projected_cash - min_cash_dollars)

    # Pass 2: BUY underweight eligible positions within spendable cash
    raw_buy_needs: List[Tuple[str, float, float]] = []
    total_buy_needed = 0.0
    for sym in ASSET_ORDER:
        if sym == "CASH":
            continue
        price = float(prices[sym])
        cur_qty = max(0.0, float(holdings.get(sym, 0.0)))
        cur_val = cur_qty * price
        target_w = max(0.0, float(target.weights.get(sym, 0.0)))
        target_val = total_value * target_w
        delta_val = target_val - cur_val
        if delta_val > min_trade_notional and target_w > 0.0:
            raw_buy_needs.append((sym, delta_val, price))
            total_buy_needed += delta_val

    if total_buy_needed > 0.0 and spendable_cash > min_trade_notional:
        # Scale buys proportionally if cash after costs is slightly tighter than desired
        max_gross_buy = spendable_cash / (1.0 + cost_rate)
        scale = min(1.0, max_gross_buy / total_buy_needed)
        for sym, desired_val, price in raw_buy_needs:
            buy_notional = desired_val * scale
            if buy_notional < min_trade_notional:
                continue
            buy_qty = buy_notional / price
            est_cost = buy_notional * cost_rate
            buys.append(
                ProposedTrade(
                    order_id=f"ORD-{client.client_id}-M{month:02d}-{sym}-B-{uuid.uuid4().hex[:8]}",
                    client_id=client.client_id,
                    month=month,
                    symbol=sym,
                    action=TradeAction.BUY,
                    quantity=round(buy_qty, 8),
                    price=price,
                    notional_value=round(buy_notional, 6),
                    estimated_cost=round(est_cost, 6),
                    reason=f"Rebalance allocate underweight {sym} ({current_weights[sym]:.2%} -> {target.weights[sym]:.2%})",
                    is_rebalance=True,
                    target_weights_after=target.weights,
                )
            )

    return sells + buys
