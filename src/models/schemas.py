"""API request/response Pydantic schemas (strictly sanitized for frontend exposure)."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from src.models.enums import (
    AgentStatus,
    ComplianceDecision,
    LiquidityNeed,
    MarketRegime,
    RiskCategory,
    SimulationStatus,
    TradeAction,
    TransactionStatus,
)


class SimulationStartRequest(BaseModel):
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    horizon_months: int = Field(default=24, ge=1, le=60)
    market_regime: MarketRegime = Field(default=MarketRegime.MIXED)
    client_count: int = Field(default=50, ge=1, le=200)
    step_delay_ms: int = Field(default=0, ge=0, le=2000)


class ManualTradeRequest(BaseModel):
    order_id: Optional[str] = None
    client_id: str = Field(..., min_length=1, max_length=32)
    symbol: str = Field(..., min_length=1, max_length=32)
    action: TradeAction
    quantity: float = Field(..., gt=0.0)
    reason: str = Field(default="Manual portfolio adjustment", max_length=256)


class DashboardSummaryResponse(BaseModel):
    total_aum: float
    initial_total_aum: float
    active_clients: int
    total_return_pct: float
    average_risk_score: float
    compliance_status: str
    compliance_breach_count: int
    executed_transactions: int
    rejected_transactions: int
    current_month: int
    horizon_months: int
    simulation_status: SimulationStatus
    aggregate_allocation: Dict[str, float]
    performance_series: List[Dict[str, Any]]


class ClientSummaryResponse(BaseModel):
    client_id: str
    name: str
    age: int
    financial_objective: str
    risk_category: RiskCategory
    risk_score: int
    investment_horizon_years: int
    initial_capital: float
    current_value: float
    cash_balance: float
    total_return_pct: float
    sharpe_ratio: float
    max_drawdown_pct: float
    liquidity_needs: LiquidityNeed
    restricted_assets: List[str]
    esg_only: bool
    max_volatility: float
    max_drawdown_limit: float


class HoldingItemResponse(BaseModel):
    symbol: str
    name: str
    asset_class: str
    quantity: float
    price: float
    market_value: float
    weight: float
    target_weight: float


class ClientDetailResponse(ClientSummaryResponse):
    holdings: List[HoldingItemResponse]
    performance_history: List[Dict[str, Any]]
    allocation_by_class: Dict[str, float]
    latest_risk: Optional[Dict[str, Any]] = None


class AgentInfoResponse(BaseModel):
    agent_name: str
    role: str
    responsibilities: List[str]
    status: AgentStatus
    decisions_count: int
    rejected_count: int
    last_execution: Optional[datetime] = None
    last_summary: Optional[str] = None


class ComplianceAuditResponse(BaseModel):
    audit_id: int
    order_id: str
    client_id: str
    month: int
    symbol: str
    action: TradeAction
    quantity: float
    notional_value: float
    decision: ComplianceDecision
    checks_passed: List[str]
    rejection_reasons: List[str]
    timestamp: datetime


class ComplianceSummaryResponse(BaseModel):
    total_checks: int
    approved_count: int
    rejected_count: int
    compliance_breaches: int
    fail_closed_active: bool
    recent_audits: List[ComplianceAuditResponse]


class TransactionResponse(BaseModel):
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
    timestamp: datetime


class SimulationStateResponse(BaseModel):
    status: SimulationStatus
    seed: int
    market_regime: MarketRegime
    current_month: int
    horizon_months: int
    client_count: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    execution_time_seconds: Optional[float] = None
    last_error: Optional[str] = None
