"""Unit tests covering all 8 autonomous agents."""

import pytest

from src.agents.client_profiling import ClientProfilingAgent
from src.agents.compliance import ComplianceAgent
from src.agents.market_intelligence import MarketIntelligenceAgent
from src.agents.orchestrator import OrchestratorAgent
from src.agents.portfolio_allocation import PortfolioAllocationAgent
from src.agents.portfolio_monitoring import PortfolioMonitoringAgent
from src.agents.risk_management import RiskManagementAgent
from src.agents.trade_execution import TradeExecutionAgent
from src.core.exceptions import InvalidClientProfileError
from src.database.base import get_db_session
from src.database.repository import PortfolioRepository
from src.models.domain import ClientProfile, ComplianceResult, ProposedTrade
from src.models.enums import (
    ComplianceDecision,
    LiquidityNeed,
    MarketRegime,
    RiskCategory,
    TradeAction,
    TransactionStatus,
)
from src.services.client_generator import generate_synthetic_clients
from src.simulation.market_data import MarketDataGenerator


def test_client_profiling_agent_valid_and_invalid():
    agent = ClientProfilingAgent()
    clients = generate_synthetic_clients(count=5, seed=42)
    enriched, log = agent.validate_and_enrich_profile(clients[0], month=0)
    assert enriched.client_id == "CLI-001"
    assert "Verified suitability" in log.summary

    bad = clients[0].model_copy(update={"risk_score": 95})  # conservative with aggressive score
    with pytest.raises(InvalidClientProfileError):
        agent.validate_and_enrich_profile(bad, month=0)

    bad_asset = clients[0].model_copy(update={"restricted_assets": ["NON_EXISTENT_TICKER"]})
    with pytest.raises(InvalidClientProfileError):
        agent.validate_and_enrich_profile(bad_asset, month=0)


def test_market_intelligence_agent_analysis():
    gen = MarketDataGenerator(seed=42, horizon_months=24, regime=MarketRegime.MIXED)
    agent = MarketIntelligenceAgent()
    snap, log = agent.analyze_market(gen, month=6)

    assert snap.month == 6
    assert snap.regime == MarketRegime.BULLISH
    assert 0.5 <= snap.market_stress_index <= 10.0
    assert len(snap.covariance_matrix) == len(snap.asset_order)
    assert "ETF_SP500" in snap.expected_annual_returns
    assert "Month 6" in log.summary


def test_portfolio_allocation_agent_adapts_to_profile():
    gen = MarketDataGenerator(seed=42, horizon_months=24, regime=MarketRegime.MIXED)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=0)
    alloc_agent = PortfolioAllocationAgent()

    clients = generate_synthetic_clients(count=6, seed=42)
    conservative = next(c for c in clients if c.risk_category == RiskCategory.CONSERVATIVE)
    aggressive = next(c for c in clients if c.risk_category == RiskCategory.AGGRESSIVE)

    t_con, _ = alloc_agent.generate_target_allocation(conservative, market)
    t_agg, _ = alloc_agent.generate_target_allocation(aggressive, market)

    assert abs(sum(t_con.weights.values()) - 1.0) <= 1e-4
    assert abs(sum(t_agg.weights.values()) - 1.0) <= 1e-4
    assert t_con.expected_volatility <= t_agg.expected_volatility + 1e-3
    assert t_con.weights["EQ_EMERGING"] == 0.0


def test_risk_management_agent_detects_breach_and_derisks():
    gen = MarketDataGenerator(seed=42, horizon_months=24, regime=MarketRegime.VOLATILE)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=8)
    clients = generate_synthetic_clients(count=3, seed=42)
    conservative = next(c for c in clients if c.risk_category == RiskCategory.CONSERVATIVE)

    # Deliberately concentrated volatile holdings
    holdings = {"EQ_US_TECH": 5000.0}
    risk_agent = RiskManagementAgent()
    assessment, _, _, derisk_mult, log = risk_agent.assess_portfolio(
        client=conservative,
        holdings=holdings,
        cash_balance=1000.0,
        market=market,
        peak_value=1_200_000.0,
        max_drawdown_seen=0.0,
    )
    assert assessment.requires_derisking is True
    assert len(assessment.breaches) >= 1
    assert derisk_mult < 1.0
    assert "DE-RISK" in log.summary


def test_portfolio_monitoring_agent_triggers_on_drift():
    mon = PortfolioMonitoringAgent()
    clients = generate_synthetic_clients(count=3, seed=42)
    client = clients[1]
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=3)

    risk, _, _, _, _ = RiskManagementAgent().assess_portfolio(
        client=client,
        holdings={"ETF_SP500": 200.0},
        cash_balance=5000.0,
        market=market,
        peak_value=100_000.0,
        max_drawdown_seen=0.0,
    )
    target_weights = {"ETF_SP500": 0.20, "ETF_AGG_BOND": 0.70, "CASH": 0.10}
    should_rebal, reasons, drift, _ = mon.evaluate_rebalance_need(
        client=client,
        holdings={"ETF_SP500": 200.0},
        cash_balance=5000.0,
        prices=market.prices,
        target_weights=target_weights,
        risk=risk,
        month=3,
    )
    assert should_rebal is True
    assert drift > 0.05
    assert any("drift" in r.lower() for r in reasons)


def test_compliance_and_execution_agents_gate_unapproved_trades(isolated_db):
    clients = generate_synthetic_clients(count=3, seed=42)
    conservative = next(c for c in clients if c.risk_category == RiskCategory.CONSERVATIVE)
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=0)

    with get_db_session() as session:
        repo = PortfolioRepository(session)
        repo.create_clients([conservative])

        trade = ProposedTrade(
            order_id="ORD-UNSUITABLE-1",
            client_id=conservative.client_id,
            month=0,
            symbol="EQ_EMERGING",
            action=TradeAction.BUY,
            quantity=100.0,
            price=market.prices["EQ_EMERGING"],
            notional_value=100.0 * market.prices["EQ_EMERGING"],
            estimated_cost=6.5,
            reason="Test unsuitable emerging market purchase",
        )
        comp_agent = ComplianceAgent()
        exec_agent = TradeExecutionAgent()
        executed_ids = set()

        comp_res, _ = comp_agent.validate_and_audit(
            repo=repo,
            trade=trade,
            client=conservative,
            holdings={},
            cash_balance=conservative.initial_capital,
            prices=market.prices,
            executed_order_ids=executed_ids,
            market=market,
        )
        assert comp_res.approved is False
        assert comp_res.decision == ComplianceDecision.REJECTED

        rec, _ = exec_agent.execute_trade(repo, trade, comp_res, executed_ids)
        assert rec.status == TransactionStatus.REJECTED
        # Cash balance must remain completely untouched
        assert repo.get_client_row(conservative.client_id).cash_balance == conservative.initial_capital
        assert repo.get_client_holdings(conservative.client_id) == {}


def test_orchestrator_agent_runs_single_month(isolated_db):
    clients = generate_synthetic_clients(count=5, seed=42)
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    orch = OrchestratorAgent()
    executed_ids = set()

    with get_db_session() as session:
        repo = PortfolioRepository(session)
        repo.create_clients(clients)
        m0 = orch.process_month(repo, gen, month=0, executed_order_ids=executed_ids)
        assert m0.clients_processed == 5
        assert m0.trades_executed > 0
        assert m0.trades_rejected == 0
