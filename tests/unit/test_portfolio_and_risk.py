"""Unit tests for MPT optimization, fallback safety, cashflows, and market shocks."""

import numpy as np
import pytest

from src.agents.market_intelligence import MarketIntelligenceAgent
from src.core.exceptions import MarketDataError
from src.models.enums import MarketRegime
from src.portfolio.optimizer import MPTOptimizer
from src.services.client_generator import generate_synthetic_clients
from src.simulation.cashflows import apply_monthly_cashflow
from src.simulation.market_data import MarketDataGenerator


def test_optimization_failure_triggers_compliant_fallback():
    clients = generate_synthetic_clients(count=10, seed=42)
    gen = MarketDataGenerator(seed=42, horizon_months=24, regime=MarketRegime.BEARISH)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=4)

    optimizer = MPTOptimizer()
    for client in clients:
        target = optimizer.optimize(client, market, force_fail_for_test=True)
        assert target.fallback_used is True
        assert target.optimization_method == "COMPLIANT_SAFE_FALLBACK"
        assert abs(sum(target.weights.values()) - 1.0) <= 1e-4
        assert target.weights["CASH"] >= client.min_cash_weight - 1e-4
        for restricted in client.restricted_assets:
            assert target.weights.get(restricted, 0.0) == 0.0


def test_missing_and_corrupted_market_data_raises_error():
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    with pytest.raises(MarketDataError):
        gen.get_prices(999)

    # Corrupt price to NaN
    gen.prices_df.loc[5, "ETF_SP500"] = np.nan
    with pytest.raises(MarketDataError):
        gen.get_prices(5)


def test_extreme_market_movement_respects_cashflows_and_bounds():
    gen = MarketDataGenerator(seed=99, horizon_months=24, regime=MarketRegime.VOLATILE)
    for m in range(0, 25):
        prices = gen.get_prices(m)
        assert all(p > 0 for p in prices.values())

    # Withdrawal exceeding cash never produces negative cash
    new_cash, cf = apply_monthly_cashflow(current_cash=2000.0, scheduled_cashflow=-5000.0, cash_monthly_rate=0.003)
    assert new_cash == 0.0
    assert cf.withdrawal_shortfall > 0.0
