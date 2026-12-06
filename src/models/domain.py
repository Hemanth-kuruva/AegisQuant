"""Core domain dataclasses and Pydantic models for internal agent communication."""

from datetime import datetime, timezone
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from src.models.enums import (
    AgentStatus,
    AssetClass,
    ComplianceDecision,
    LiquidityNeed,
    MarketRegime,
    RiskCategory,
    TradeAction,
    TransactionStatus,
)


class AssetDefinition(BaseModel):
    """Static definition and baseline risk/return characteristics of an investable asset."""

    symbol: str
    name: str
    asset_class: AssetClass
    sector: str
    annual_expected_return: float
    annual_volatility: float
    initial_price: float
    risk_tier: int = Field(ge=1, le=5, description="1=cash/treasury, 5=emerging/high-yield")
    esg_compliant: bool = True
    liquidity_score: float = Field(default=1.0, ge=0.0, le=1.0)


class ClientProfile(BaseModel):
    """Suitability and constraint profile for an independently managed client."""

    client_id: str
    name: str
    age: int = Field(ge=18, le=100)
    financial_objective: str
    risk_category: RiskCategory
    risk_score: int = Field(ge=1, le=100)
    investment_horizon_years: int = Field(ge=1, le=50)
    initial_capital: float = Field(gt=0.0)
    liquidity_needs: LiquidityNeed
    monthly_cashflow: float = Field(default=0.0, description="Net monthly deposit (+) or withdrawal (-)")
    restricted_assets: List[str] = Field(default_factory=list)
    esg_only: bool = False
    max_volatility: float = Field(gt=0.0, le=1.0)
    max_drawdown_limit: float = Field(gt=0.0, le=1.0)
    max_single_asset_weight: float = Field(gt=0.0, le=1.0)
    max_equity_weight: float = Field(ge=0.0, le=1.0)
    min_cash_weight: float = Field(ge=0.0, le=1.0)


class MarketSnapshot(BaseModel):
    """Analyzed market state produced by Market Intelligence Agent."""

    month: int
    regime: MarketRegime
    prices: Dict[str, float]
    monthly_returns: Dict[str, float]
    expected_annual_returns: Dict[str, float]
    annual_volatilities: Dict[str, float]
    covariance_matrix: List[List[float]]
    asset_order: List[str]
    market_stress_index: float = Field(ge=0.0, le=10.0)


class AllocationTarget(BaseModel):
    """Target portfolio weights produced by Portfolio Allocation Agent."""

    client_id: str
    month: int
    weights: Dict[str, float]
    expected_return: float
    expected_volatility: float
    sharpe_ratio: float
    optimization_method: str
    fallback_used: bool = False
    rationale: str


class RiskAssessment(BaseModel):
    """Portfolio risk metrics and limit evaluation from Risk Management Agent."""

    client_id: str
    month: int
    portfolio_value: float
    portfolio_volatility: float
    concentration_hhi: float
    max_single_weight: float
    equity_exposure: float
    cash_weight: float
    current_drawdown: float
    max_drawdown_seen: float
    risk_score: float
    breaches: List[str] = Field(default_factory=list)
    requires_derisking: bool = False


class ProposedTrade(BaseModel):
    """A proposed order before compliance validation."""

    order_id: str
    client_id: str
    month: int
    symbol: str
    action: TradeAction
    quantity: float = Field(gt=0.0)
    price: float = Field(gt=0.0)
    notional_value: float = Field(gt=0.0)
    estimated_cost: float = Field(ge=0.0)
    reason: str
    is_rebalance: bool = True
    target_weights_after: Optional[Dict[str, float]] = None


class ComplianceResult(BaseModel):
    """Result from the centralized Compliance Agent / Validator."""

    order_id: str
    client_id: str
    decision: ComplianceDecision
    approved: bool
    checks_passed: List[str] = Field(default_factory=list)
    rejection_reasons: List[str] = Field(default_factory=list)
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TradeExecutionRecord(BaseModel):
    """Executed or rejected transaction record persisted for auditability."""

    transaction_id: str
    order_id: str
    client_id: str
    month: int
    symbol: str
    action: TradeAction
    quantity: float
    execution_price: float
    notional_value: float
    transaction_cost: float
    status: TransactionStatus
    compliance_decision: ComplianceDecision
    compliance_reason: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentDecisionLog(BaseModel):
    """Structured decision log entry for any agent."""

    agent_name: str
    client_id: Optional[str] = None
    month: Optional[int] = None
    status: AgentStatus
    summary: str
    details: Dict[str, object] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
