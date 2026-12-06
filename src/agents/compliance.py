"""Compliance Agent: centralized fail-closed validation and audit logging."""

from typing import Dict, Optional, Set, Tuple

from src.agents.base import BaseAgent
from src.compliance.validator import ComplianceValidator
from src.database.repository import PortfolioRepository
from src.models.domain import (
    AgentDecisionLog,
    ClientProfile,
    ComplianceResult,
    MarketSnapshot,
    ProposedTrade,
)
from src.models.enums import AgentStatus


class ComplianceAgent(BaseAgent):
    agent_name = "ComplianceAgent"
    role = "Fail-Closed Regulatory & Mandate Gatekeeper"
    responsibilities = [
        "Validate every proposed trade before execution",
        "Reject unsuitable assets, restricted securities, and risk breaches",
        "Persist immutable audit trails for both approved and rejected trades",
    ]

    def __init__(self, validator: ComplianceValidator | None = None) -> None:
        self.validator = validator or ComplianceValidator()

    def validate_and_audit(
        self,
        repo: PortfolioRepository,
        trade: ProposedTrade,
        client: Optional[ClientProfile],
        holdings: Dict[str, float],
        cash_balance: float,
        prices: Dict[str, float],
        executed_order_ids: Set[str],
        market: Optional[MarketSnapshot] = None,
        fail_closed_simulation_error: bool = False,
    ) -> Tuple[ComplianceResult, AgentDecisionLog]:
        """Run centralized fail-closed validation and persist audit log."""
        result = self.validator.validate_trade(
            trade=trade,
            client=client,
            holdings=holdings,
            cash_balance=cash_balance,
            prices=prices,
            executed_order_ids=executed_order_ids,
            market=market,
            fail_closed_simulation_error=fail_closed_simulation_error,
        )

        repo.save_compliance_audit(trade, result)

        if result.approved:
            log = self.make_log(
                summary=f"APPROVED {trade.action.value} {trade.quantity:.4f} {trade.symbol} for {trade.client_id}",
                status=AgentStatus.COMPLETED,
                client_id=trade.client_id,
                month=trade.month,
                details={"order_id": trade.order_id, "checks_passed": result.checks_passed},
            )
        else:
            log = self.make_log(
                summary=(
                    f"REJECTED {trade.action.value} {trade.symbol} for {trade.client_id}: "
                    f"{'; '.join(result.rejection_reasons)}"
                ),
                status=AgentStatus.WARNING,
                client_id=trade.client_id,
                month=trade.month,
                details={
                    "order_id": trade.order_id,
                    "rejection_reasons": result.rejection_reasons,
                },
            )
        return result, log
