"""Centralized fail-closed ComplianceValidator enforcing all non-negotiable invariants."""

from typing import Dict, List, Optional, Set

from src.core.config import get_settings
from src.models.domain import ClientProfile, ComplianceResult, MarketSnapshot, ProposedTrade
from src.models.enums import ComplianceDecision
from src.compliance.rules import (
    check_asset_and_suitability,
    check_balance_and_holdings,
    check_client_validity,
    check_duplicate_order,
    check_post_trade_risk_and_weights,
)


class ComplianceValidator:
    """Fail-closed centralized compliance gatekeeper.

    Any unhandled error or missing context automatically results in REJECTED.
    """

    def __init__(self, weight_tolerance: float | None = None) -> None:
        settings = get_settings()
        self.weight_tolerance = (
            settings.weight_sum_tolerance if weight_tolerance is None else weight_tolerance
        )

    def validate_trade(
        self,
        trade: ProposedTrade,
        client: Optional[ClientProfile],
        holdings: Dict[str, float],
        cash_balance: float,
        prices: Dict[str, float],
        executed_order_ids: Set[str],
        market: Optional[MarketSnapshot] = None,
        fail_closed_simulation_error: bool = False,
    ) -> ComplianceResult:
        """Evaluate every compliance invariant; reject if any check fails or errors."""
        checks_passed: List[str] = []
        rejection_reasons: List[str] = []

        try:
            if fail_closed_simulation_error:
                raise RuntimeError("Compliance subsystem unavailable (fail-closed test)")

            ok_client, msg_client = check_client_validity(trade, client)
            if ok_client:
                checks_passed.append(msg_client)
            else:
                rejection_reasons.append(msg_client)
                return ComplianceResult(
                    order_id=trade.order_id,
                    client_id=trade.client_id,
                    decision=ComplianceDecision.REJECTED,
                    approved=False,
                    checks_passed=checks_passed,
                    rejection_reasons=rejection_reasons,
                )

            assert client is not None  # guaranteed by check_client_validity

            ok_dup, msg_dup = check_duplicate_order(trade, executed_order_ids)
            if ok_dup:
                checks_passed.append(msg_dup)
            else:
                rejection_reasons.append(msg_dup)

            ok_suit, msg_suit = check_asset_and_suitability(trade, client)
            if ok_suit:
                checks_passed.append(msg_suit)
            else:
                rejection_reasons.append(msg_suit)

            ok_bal, msg_bal = check_balance_and_holdings(trade, holdings, cash_balance)
            if ok_bal:
                checks_passed.append(msg_bal)
            else:
                rejection_reasons.append(msg_bal)

            if not rejection_reasons:
                ok_risk, msg_risk = check_post_trade_risk_and_weights(
                    trade=trade,
                    client=client,
                    holdings=holdings,
                    cash_balance=cash_balance,
                    prices=prices,
                    market=market,
                    weight_tolerance=self.weight_tolerance,
                )
                if ok_risk:
                    checks_passed.append(msg_risk)
                else:
                    rejection_reasons.append(msg_risk)

        except Exception as exc:
            # Fail-closed invariant: if compliance validation cannot complete, reject!
            rejection_reasons.append(f"FAIL_CLOSED_EXCEPTION: {exc}")

        approved = len(rejection_reasons) == 0
        return ComplianceResult(
            order_id=trade.order_id,
            client_id=trade.client_id,
            decision=ComplianceDecision.APPROVED if approved else ComplianceDecision.REJECTED,
            approved=approved,
            checks_passed=checks_passed,
            rejection_reasons=rejection_reasons,
        )
