"""Centralized configuration for the Autonomous Portfolio Management System."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="Autonomous Portfolio Management System")
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")

    database_url: str = Field(
        default=f"sqlite:///{(BASE_DIR / 'data' / 'portfolio_system.db').as_posix()}"
    )

    default_random_seed: int = Field(default=42, ge=0)
    default_client_count: int = Field(default=50, ge=1, le=500)
    default_horizon_months: int = Field(default=24, ge=1, le=120)
    default_market_regime: str = Field(default="mixed")

    risk_free_rate_annual: float = Field(default=0.04, ge=0.0, le=0.25)
    transaction_cost_bps: float = Field(default=10.0, ge=0.0, le=200.0)
    weight_sum_tolerance: float = Field(default=1e-4, gt=0.0, le=1e-2)
    rebalance_drift_threshold: float = Field(default=0.05, gt=0.0, le=0.5)

    cors_origins: str = Field(
        default="http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000"
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def transaction_cost_rate(self) -> float:
        return self.transaction_cost_bps / 10_000.0


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
