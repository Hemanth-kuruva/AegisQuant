"""Trade Execution Agent: executes only compliance-approved orders atomically."""

from typing import Dict, Optional, Set, Tuple
import uuid

from src.agents.base import BaseAgent
from src.core.config import get_settings
from src.database.repository import PortfolioRepository
from src.models.domain import (
    AgentDecisionLog,
    ComplianceResult,
    ProposedTrade,
    TradeExecutionRecord,
)
from src.models.enums import (
    AgentStatus,
    ComplianceDecision,
    TradeAction,
    TransactionStatus,
)
from src.utils.locks import ClientLockManager


class TradeExecutionAgent(BaseAgent):
    agent_name = "TradeExecutionAgent"
    role = "Atomic Order Executor & Ledger Integrity Enforcer"
    responsibilities = [
        "Execute exclusively compliance-approved trades under per-client locks",
        "Enforce positive cash balances, holdings sufficiency, and duplicate prevention",
        "Record rejected/failed orders in audit ledger without mutating portfolio balances",
    ]

    def __init__(self, lock_manager: Optional[ClientLockManager] = None) -> None:
        self.lock_manager = lock_manager or ClientLockManager()

    def execute_trade(
        self,
        repo: PortfolioRepository,
        trade: ProposedTrade,
        compliance: ComplianceResult,
        executed_order_ids: Set[str],
    ) -> Tuple[TradeExecutionRecord, AgentDecisionLog]:
        """Execute trade atomically ONLY if compliance approved; otherwise record rejection safely."""
        settings = get_settings()
        tx_id = f"TX-{uuid.uuid4().hex[:12].upper()}"

        # Mandatory fail-closed gate: never execute without explicit Compliance approval
        if (
            not compliance.approved
            or compliance.decision != ComplianceDecision.APPROVED
            or compliance.order_id != trade.order_id
            or compliance.client_id != trade.client_id
        ):
            reason = "; ".join(compliance.rejection_reasons) or "Compliance approval missing or mismatched"
            record = TradeExecutionRecord(
                transaction_id=tx_id,
                order_id=trade.order_id,
                client_id=trade.client_id,
                month=trade.month,
                symbol=trade.symbol,
                action=trade.action,
                quantity=trade.quantity,
                execution_price=trade.price,
                notional_value=trade.notional_value,
                transaction_cost=0.0,
                status=TransactionStatus.REJECTED,
                compliance_decision=ComplianceDecision.REJECTED,
                compliance_reason=reason,
            )
            # Note: store rejected transaction record without touching balances
            # Use unique suffix if order_id already exists (e.g. duplicate order rejection)
            if trade.order_id in executed_order_ids:
                record.order_id = f"{trade.order_id}-DUP-{uuid.uuid4().hex[:6]}"
            repo.save_transaction_record(record)
            log = self.make_log(
                summary=f"Blocked execution of {trade.order_id} ({trade.client_id}): {reason}",
                status=AgentStatus.WARNING,
                client_id=trade.client_id,
                month=trade.month,
                details={"transaction_id": tx_id, "status": "REJECTED", "reason": reason},
            )
            return record, log

        # Acquire isolated per-client lock for atomic execution
        with self.lock_manager.acquire_client(trade.client_id):
            if trade.order_id in executed_order_ids or trade.order_id in repo.get_executed_order_ids(trade.client_id):
                reason = f"Duplicate order_id '{trade.order_id}' blocked at execution"
                record = TradeExecutionRecord(
                    transaction_id=tx_id,
                    order_id=f"{trade.order_id}-DUP-{uuid.uuid4().hex[:6]}",
                    client_id=trade.client_id,
                    month=trade.month,
                    symbol=trade.symbol,
                    action=trade.action,
                    quantity=trade.quantity,
                    execution_price=trade.price,
                    notional_value=trade.notional_value,
                    transaction_cost=0.0,
                    status=TransactionStatus.REJECTED,
                    compliance_decision=ComplianceDecision.REJECTED,
                    compliance_reason=reason,
                )
                repo.save_transaction_record(record)
                return record, self.make_log(
                    summary=reason,
                    status=AgentStatus.WARNING,
                    client_id=trade.client_id,
                    month=trade.month,
                )

            client_row = repo.get_client_row(trade.client_id)
            holdings: Dict[str, float] = repo.get_client_holdings(trade.client_id)
            cash = float(client_row.cash_balance)
            cur_qty = float(holdings.get(trade.symbol, 0.0))

            cost = round(trade.notional_value * settings.transaction_cost_rate, 6)

            if trade.action == TradeAction.BUY:
                total_debit = trade.notional_value + cost
                if cash - total_debit < -1e-6:
                    reason = f"Execution guard: insufficient cash (${cash:,.2f} < ${total_debit:,.2f})"
                    record = TradeExecutionRecord(
                        transaction_id=tx_id,
                        order_id=trade.order_id,
                        client_id=trade.client_id,
                        month=trade.month,
                        symbol=trade.symbol,
                        action=trade.action,
                        quantity=trade.quantity,
                        execution_price=trade.price,
                        notional_value=trade.notional_value,
                        transaction_cost=0.0,
                        status=TransactionStatus.FAILED,
                        compliance_decision=ComplianceDecision.APPROVED,
                        compliance_reason=reason,
                    )
                    repo.save_transaction_record(record)
                    executed_order_ids.add(trade.order_id)
                    return record, self.make_log(
                        summary=reason,
                        status=AgentStatus.WARNING,
                        client_id=trade.client_id,
                        month=trade.month,
                    )
                new_cash = max(0.0, cash - total_debit)
                new_qty = cur_qty + trade.quantity
            else:
                if trade.quantity > cur_qty + 1e-8:
                    reason = f"Execution guard: insufficient holdings ({cur_qty:.6f} < {trade.quantity:.6f})"
                    record = TradeExecutionRecord(
                        transaction_id=tx_id,
                        order_id=trade.order_id,
                        client_id=trade.client_id,
                        month=trade.month,
                        symbol=trade.symbol,
                        action=trade.action,
                        quantity=trade.quantity,
                        execution_price=trade.price,
                        notional_value=trade.notional_value,
                        transaction_cost=0.0,
                        status=TransactionStatus.FAILED,
                        compliance_decision=ComplianceDecision.APPROVED,
                        compliance_reason=reason,
                    )
                    repo.save_transaction_record(record)
                    executed_order_ids.add(trade.order_id)
                    return record, self.make_log(
                        summary=reason,
                        status=AgentStatus.WARNING,
                        client_id=trade.client_id,
                        month=trade.month,
                    )
                new_qty = max(0.0, cur_qty - trade.quantity)
                new_cash = cash + max(0.0, trade.notional_value - cost)

            record = TradeExecutionRecord(
                transaction_id=tx_id,
                order_id=trade.order_id,
                client_id=trade.client_id,
                month=trade.month,
                symbol=trade.symbol,
                action=trade.action,
                quantity=trade.quantity,
                execution_price=trade.price,
                notional_value=trade.notional_value,
                transaction_cost=cost,
                status=TransactionStatus.EXECUTED,
                compliance_decision=ComplianceDecision.APPROVED,
                compliance_reason="All compliance & execution checks passed",
            )
            repo.apply_executed_trade_atomically(
                record=record,
                new_cash_balance=new_cash,
                new_symbol_quantity=new_qty,
            )
            executed_order_ids.add(trade.order_id)

            log = self.make_log(
                summary=(
                    f"EXECUTED {trade.action.value} {trade.quantity:.4f} {trade.symbol} @ "
                    f"${trade.price:.2f} for {trade.client_id}"
                ),
                status=AgentStatus.COMPLETED,
                client_id=trade.client_id,
                month=trade.month,
                details={
                    "transaction_id": tx_id,
                    "notional": trade.notional_value,
                    "cost": cost,
                },
            )
            return record, log
