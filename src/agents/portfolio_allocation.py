"""Portfolio Allocation Agent: computes MPT target weights tailored to client & regime."""

from typing import Tuple

from src.agents.base import BaseAgent
from src.models.domain import AgentDecisionLog, AllocationTarget, ClientProfile, MarketSnapshot
from src.models.enums import AgentStatus
from src.portfolio.optimizer import MPTOptimizer


class PortfolioAllocationAgent(BaseAgent):
    agent_name = "PortfolioAllocationAgent"
    role = "MPT Mean-Variance & Sharpe Optimizer"
    responsibilities = [
        "Determine target asset allocation based on client risk tolerance and constraints",
        "Maximize risk-adjusted return (Sharpe / utility) across 4 asset classes",
        "Switch to safe compliant fallback if numerical optimization fails",
    ]

    def __init__(self, optimizer: MPTOptimizer | None = None) -> None:
        self.optimizer = optimizer or MPTOptimizer()

    def generate_target_allocation(
        self,
        client: ClientProfile,
        market: MarketSnapshot,
        derisk_multiplier: float = 1.0,
        force_fail_for_test: bool = False,
    ) -> Tuple[AllocationTarget, AgentDecisionLog]:
        """Produce optimal or fallback compliant AllocationTarget."""
        target = self.optimizer.optimize(
            client=client,
            market=market,
            derisk_multiplier=derisk_multiplier,
            force_fail_for_test=force_fail_for_test,
        )

        status = AgentStatus.WARNING if target.fallback_used else AgentStatus.COMPLETED
        log = self.make_log(
            summary=(
                f"{client.client_id} M{market.month}: {target.optimization_method} "
                f"E[R]={target.expected_return:.1%}, Vol={target.expected_volatility:.1%}, "
                f"Sharpe={target.sharpe_ratio:.2f}"
            ),
            status=status,
            client_id=client.client_id,
            month=market.month,
            details={
                "method": target.optimization_method,
                "fallback_used": target.fallback_used,
                "expected_return": round(target.expected_return, 4),
                "expected_volatility": round(target.expected_volatility, 4),
                "sharpe_ratio": round(target.sharpe_ratio, 4),
            },
        )
        return target, log
