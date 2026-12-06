"""Client cashflow processor handling monthly deposits, withdrawals, and cash yield."""

from dataclasses import dataclass
from typing import Tuple


@dataclass
class CashflowResult:
    cash_delta: float
    applied_deposit: float
    applied_withdrawal: float
    cash_yield_earned: float
    withdrawal_shortfall: float


def apply_monthly_cashflow(
    current_cash: float,
    scheduled_cashflow: float,
    cash_monthly_rate: float,
) -> Tuple[float, CashflowResult]:
    """Apply money-market yield and scheduled deposit/withdrawal safely.

    Never allows cash to go negative: if a withdrawal exceeds available cash,
    the withdrawal is capped to available cash and the shortfall is flagged
    so rebalancing/liquidation can raise liquidity before next withdrawal.
    """
    yield_earned = max(0.0, current_cash) * max(0.0, cash_monthly_rate)
    new_cash = current_cash + yield_earned

    applied_deposit = 0.0
    applied_withdrawal = 0.0
    shortfall = 0.0

    if scheduled_cashflow > 0.0:
        applied_deposit = scheduled_cashflow
        new_cash += applied_deposit
    elif scheduled_cashflow < 0.0:
        requested = abs(scheduled_cashflow)
        if new_cash >= requested:
            applied_withdrawal = requested
            new_cash -= requested
        else:
            applied_withdrawal = new_cash
            shortfall = requested - new_cash
            new_cash = 0.0

    return new_cash, CashflowResult(
        cash_delta=new_cash - current_cash,
        applied_deposit=applied_deposit,
        applied_withdrawal=applied_withdrawal,
        cash_yield_earned=yield_earned,
        withdrawal_shortfall=shortfall,
    )
