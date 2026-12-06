"""Base agent contract and metadata registry."""

from abc import ABC
from typing import Dict, List, Optional
from src.models.domain import AgentDecisionLog
from src.models.enums import AgentStatus


class BaseAgent(ABC):
    """Abstract base class for all autonomous agents in the system."""

    agent_name: str
    role: str
    responsibilities: List[str]

    def make_log(
        self,
        summary: str,
        status: AgentStatus = AgentStatus.COMPLETED,
        client_id: Optional[str] = None,
        month: Optional[int] = None,
        details: Optional[Dict[str, object]] = None,
    ) -> AgentDecisionLog:
        return AgentDecisionLog(
            agent_name=self.agent_name,
            client_id=client_id,
            month=month,
            status=status,
            summary=summary,
            details=details or {},
        )


AGENT_CATALOG: List[Dict[str, object]] = [
    {
        "agent_name": "ClientProfilingAgent",
        "role": "Suitability & Investor Constraint Analyst",
        "responsibilities": [
            "Validate client financial objectives, horizon, and liquidity needs",
            "Classify risk category (conservative, moderate, aggressive) and risk score",
            "Enforce investment constraints, ESG mandates, and asset exclusions",
        ],
    },
    {
        "agent_name": "MarketIntelligenceAgent",
        "role": "Quantitative Market Regime & Covariance Analyst",
        "responsibilities": [
            "Analyze rolling synthetic market price & return series",
            "Estimate shrinkage expected returns, volatilities, and PSD covariance matrix",
            "Detect market regime (bullish, bearish, volatile, sideways) and stress index",
        ],
    },
    {
        "agent_name": "PortfolioAllocationAgent",
        "role": "MPT Mean-Variance & Sharpe Optimizer",
        "responsibilities": [
            "Generate client-specific target portfolio weights via SciPy SLSQP",
            "Respect position concentration, equity exposure, and cash reserve bounds",
            "Activate deterministic compliant fallback if optimization fails",
        ],
    },
    {
        "agent_name": "RiskManagementAgent",
        "role": "Portfolio Volatility, Concentration & Drawdown Monitor",
        "responsibilities": [
            "Compute real-time portfolio volatility, HHI concentration, and drawdown",
            "Detect portfolios approaching or breaching client risk thresholds",
            "Issue quantitative de-risking multipliers when drawdown or volatility spikes",
        ],
    },
    {
        "agent_name": "ComplianceAgent",
        "role": "Fail-Closed Regulatory & Mandate Gatekeeper",
        "responsibilities": [
            "Validate every proposed trade against 14+ non-negotiable invariants",
            "Block restricted assets, unsuitable risk tiers, and limit breaches",
            "Record immutable compliance audit logs for approved and rejected orders",
        ],
    },
    {
        "agent_name": "TradeExecutionAgent",
        "role": "Atomic Order Executor & Ledger Integrity Enforcer",
        "responsibilities": [
            "Execute exclusively compliance-approved orders under per-client locks",
            "Prevent duplicate orders, negative cash balances, and overselling",
            "Maintain atomic transaction records without altering balances on rejections",
        ],
    },
    {
        "agent_name": "PortfolioMonitoringAgent",
        "role": "Continuous Drift & Rebalance Trigger Controller",
        "responsibilities": [
            "Monitor weight drift against target allocation each month",
            "Detect liquidity shortfalls from client withdrawals or risk breaches",
            "Trigger compliant rebalancing workflows when thresholds are crossed",
        ],
    },
    {
        "agent_name": "OrchestratorAgent",
        "role": "Multi-Agent Pipeline & Fault-Tolerant Coordinator",
        "responsibilities": [
            "Coordinate deterministic execution order across all 7 specialist agents",
            "Enforce client isolation across all 50 accounts",
            "Manage retries, transaction consistency, and mandatory compliance gating",
        ],
    },
]
