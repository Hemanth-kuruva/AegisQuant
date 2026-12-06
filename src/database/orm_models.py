"""SQLAlchemy ORM models for persistent multi-client portfolios, audits, and agent logs."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.database.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ClientORM(Base):
    __tablename__ = "clients"

    client_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    financial_objective: Mapped[str] = mapped_column(String(128), nullable=False)
    risk_category: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    investment_horizon_years: Mapped[int] = mapped_column(Integer, nullable=False)
    initial_capital: Mapped[float] = mapped_column(Float, nullable=False)
    cash_balance: Mapped[float] = mapped_column(Float, nullable=False)
    liquidity_needs: Mapped[str] = mapped_column(String(32), nullable=False)
    monthly_cashflow: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    restricted_assets_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    esg_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_volatility: Mapped[float] = mapped_column(Float, nullable=False)
    max_drawdown_limit: Mapped[float] = mapped_column(Float, nullable=False)
    max_single_asset_weight: Mapped[float] = mapped_column(Float, nullable=False)
    max_equity_weight: Mapped[float] = mapped_column(Float, nullable=False)
    min_cash_weight: Mapped[float] = mapped_column(Float, nullable=False)
    peak_value: Mapped[float] = mapped_column(Float, nullable=False)
    max_drawdown_seen: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


class PortfolioHoldingORM(Base):
    __tablename__ = "portfolio_holdings"
    __table_args__ = (UniqueConstraint("client_id", "symbol", name="uq_client_symbol"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    client_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("clients.client_id", ondelete="CASCADE"), index=True
    )
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    target_weight: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


class PortfolioSnapshotORM(Base):
    __tablename__ = "portfolio_snapshots"
    __table_args__ = (UniqueConstraint("client_id", "month", name="uq_client_month"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    client_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("clients.client_id", ondelete="CASCADE"), index=True
    )
    month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    total_value: Mapped[float] = mapped_column(Float, nullable=False)
    cash_balance: Mapped[float] = mapped_column(Float, nullable=False)
    monthly_return: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cumulative_return: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    portfolio_volatility: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    drawdown: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sharpe_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    weights_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    regime: Mapped[str] = mapped_column(String(32), nullable=False, default="mixed")


class TransactionORM(Base):
    __tablename__ = "transactions"

    transaction_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(96), unique=True, nullable=False, index=True)
    client_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    execution_price: Mapped[float] = mapped_column(Float, nullable=False)
    notional_value: Mapped[float] = mapped_column(Float, nullable=False)
    transaction_cost: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    compliance_decision: Mapped[str] = mapped_column(String(24), nullable=False)
    compliance_reason: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class ComplianceAuditORM(Base):
    __tablename__ = "compliance_audits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    client_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    notional_value: Mapped[float] = mapped_column(Float, nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    checks_passed_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    rejection_reasons_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class AgentEventORM(Base):
    __tablename__ = "agent_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    client_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class SimulationRunORM(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    market_regime: Mapped[str] = mapped_column(String(32), nullable=False)
    current_month: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    horizon_months: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    client_count: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    execution_time_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
