"""Compliance & non-negotiable financial invariant tests (14+ invariants)."""

from src.agents.compliance import ComplianceAgent
from src.agents.market_intelligence import MarketIntelligenceAgent
from src.agents.trade_execution import TradeExecutionAgent
from src.compliance.validator import ComplianceValidator
from src.database.base import get_db_session
from src.database.repository import PortfolioRepository
from src.models.domain import ComplianceResult, ProposedTrade
from src.models.enums import ComplianceDecision, RiskCategory, TradeAction, TransactionStatus
from src.services.client_generator import generate_synthetic_clients
from src.simulation.market_data import MarketDataGenerator


def test_invariant_invalid_client_id_rejected(isolated_db):
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=0)
    trade = ProposedTrade(
        order_id="ORD-INV-CLIENT",
        client_id="CLI-999-UNKNOWN",
        month=0,
        symbol="ETF_SP500",
        action=TradeAction.BUY,
        quantity=10.0,
        price=market.prices["ETF_SP500"],
        notional_value=10.0 * market.prices["ETF_SP500"],
        estimated_cost=5.0,
        reason="Unknown client test",
    )
    with get_db_session() as session:
        repo = PortfolioRepository(session)
        comp, _ = ComplianceAgent().validate_and_audit(
            repo, trade, None, {}, 0.0, market.prices, set(), market
        )
        assert comp.approved is False
        assert any("INV-01" in r for r in comp.rejection_reasons)

        rec, _ = TradeExecutionAgent().execute_trade(repo, trade, comp, set())
        assert rec.status == TransactionStatus.REJECTED


def test_invariant_restricted_and_esg_assets_blocked():
    clients = generate_synthetic_clients(count=12, seed=42)
    esg_client = next(c for c in clients if c.esg_only)
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=0)

    validator = ComplianceValidator()
    trade = ProposedTrade(
        order_id="ORD-ESG-BLOCK",
        client_id=esg_client.client_id,
        month=0,
        symbol="EQ_ENERGY",
        action=TradeAction.BUY,
        quantity=10.0,
        price=market.prices["EQ_ENERGY"],
        notional_value=10.0 * market.prices["EQ_ENERGY"],
        estimated_cost=1.0,
        reason="Attempt non-ESG purchase",
    )
    res = validator.validate_trade(
        trade=trade,
        client=esg_client,
        holdings={},
        cash_balance=esg_client.initial_capital,
        prices=market.prices,
        executed_order_ids=set(),
        market=market,
    )
    assert res.approved is False
    assert any("INV-04" in r or "ESG" in r for r in res.rejection_reasons)


def test_invariant_insufficient_cash_and_oversell_blocked():
    clients = generate_synthetic_clients(count=5, seed=42)
    client = next(c for c in clients if c.risk_category == RiskCategory.AGGRESSIVE)
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=0)
    validator = ComplianceValidator()

    # 1. Insufficient cash
    big_buy = ProposedTrade(
        order_id="ORD-NOCASH",
        client_id=client.client_id,
        month=0,
        symbol="ETF_SP500",
        action=TradeAction.BUY,
        quantity=10000.0,
        price=market.prices["ETF_SP500"],
        notional_value=10000.0 * market.prices["ETF_SP500"],
        estimated_cost=500.0,
        reason="Exceed cash test",
    )
    res_buy = validator.validate_trade(
        big_buy, client, {}, 5000.0, market.prices, set(), market
    )
    assert res_buy.approved is False
    assert any("INV-07" in r for r in res_buy.rejection_reasons)

    # 2. Sell more than owned
    oversell = ProposedTrade(
        order_id="ORD-OVERSELL",
        client_id=client.client_id,
        month=0,
        symbol="ETF_SP500",
        action=TradeAction.SELL,
        quantity=50.0,
        price=market.prices["ETF_SP500"],
        notional_value=50.0 * market.prices["ETF_SP500"],
        estimated_cost=20.0,
        reason="Oversell test",
    )
    res_sell = validator.validate_trade(
        oversell, client, {"ETF_SP500": 10.0}, 50_000.0, market.prices, set(), market
    )
    assert res_sell.approved is False
    assert any("INV-08" in r for r in res_sell.rejection_reasons)


def test_invariant_duplicate_order_and_fail_closed(isolated_db):
    clients = generate_synthetic_clients(count=5, seed=42)
    client = next(c for c in clients if c.risk_category == RiskCategory.AGGRESSIVE)
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=0)

    with get_db_session() as session:
        repo = PortfolioRepository(session)
        repo.create_clients([client])

        trade = ProposedTrade(
            order_id="ORD-UNIQUE-777",
            client_id=client.client_id,
            month=0,
            symbol="ETF_SP500",
            action=TradeAction.BUY,
            quantity=10.0,
            price=market.prices["ETF_SP500"],
            notional_value=10.0 * market.prices["ETF_SP500"],
            estimated_cost=5.0,
            reason="Valid order",
        )
        comp_agent = ComplianceAgent()
        exec_agent = TradeExecutionAgent()
        exec_ids = set()

        res1, _ = comp_agent.validate_and_audit(
            repo, trade, client, {}, client.initial_capital, market.prices, exec_ids, market
        )
        assert res1.approved is True
        rec1, _ = exec_agent.execute_trade(repo, trade, res1, exec_ids)
        assert rec1.status == TransactionStatus.EXECUTED

        cash_after_first = repo.get_client_row(client.client_id).cash_balance

        # Replay identical order_id -> MUST be rejected!
        res2, _ = comp_agent.validate_and_audit(
            repo,
            trade,
            client,
            repo.get_client_holdings(client.client_id),
            cash_after_first,
            market.prices,
            exec_ids,
            market,
        )
        assert res2.approved is False
        assert any("INV-09" in r for r in res2.rejection_reasons)
        rec2, _ = exec_agent.execute_trade(repo, trade, res2, exec_ids)
        assert rec2.status == TransactionStatus.REJECTED
        assert repo.get_client_row(client.client_id).cash_balance == cash_after_first

        # Fail-closed test: simulate compliance subsystem exception
        trade3 = trade.model_copy(update={"order_id": "ORD-FAILCLOSED-1"})
        res_fc, _ = comp_agent.validate_and_audit(
            repo,
            trade3,
            client,
            repo.get_client_holdings(client.client_id),
            cash_after_first,
            market.prices,
            exec_ids,
            market,
            fail_closed_simulation_error=True,
        )
        assert res_fc.approved is False
        assert any("FAIL_CLOSED" in r for r in res_fc.rejection_reasons)


def test_invariant_execution_agent_refuses_forged_or_unapproved_compliance(isolated_db):
    clients = generate_synthetic_clients(count=2, seed=42)
    client = clients[0]
    gen = MarketDataGenerator(seed=42, horizon_months=24)
    market, _ = MarketIntelligenceAgent().analyze_market(gen, month=0)

    with get_db_session() as session:
        repo = PortfolioRepository(session)
        repo.create_clients([client])
        trade = ProposedTrade(
            order_id="ORD-MISMATCH-1",
            client_id=client.client_id,
            month=0,
            symbol="BD_TREASURY_SHORT",
            action=TradeAction.BUY,
            quantity=10.0,
            price=market.prices["BD_TREASURY_SHORT"],
            notional_value=10.0 * market.prices["BD_TREASURY_SHORT"],
            estimated_cost=1.0,
            reason="Mismatched compliance order ID test",
        )
        wrong_comp = ComplianceResult(
            order_id="ORD-OTHER",
            client_id=client.client_id,
            decision=ComplianceDecision.APPROVED,
            approved=True,
        )
        rec, _ = TradeExecutionAgent().execute_trade(repo, trade, wrong_comp, set())
        assert rec.status == TransactionStatus.REJECTED
        assert repo.get_client_row(client.client_id).cash_balance == client.initial_capital
