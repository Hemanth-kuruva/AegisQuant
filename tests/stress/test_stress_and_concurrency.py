"""Stress & concurrency tests verifying zero breaches under adversarial conditions."""

from concurrent.futures import ThreadPoolExecutor
import uuid

from src.agents.market_intelligence import MarketIntelligenceAgent
from src.database.base import get_db_session
from src.database.repository import PortfolioRepository
from src.models.domain import ProposedTrade
from src.models.enums import MarketRegime, TradeAction
from src.simulation.market_data import MarketDataGenerator


def test_concurrent_transactions_no_double_allocation_or_negative_cash(fresh_sim_service):
    """Fire concurrent buy orders against CLI-003 trying to overspend cash."""
    with get_db_session() as session:
        repo = PortfolioRepository(session)
        c3 = repo.get_client_profile("CLI-003")
        assert c3 is not None
        # Reset CLI-003 cash to exact amount enough for ~1.5 orders so race would overspend if unlocked
        repo.update_client_cash("CLI-003", 15_000.0)

    market = fresh_sim_service.get_current_market_snapshot()
    price = market.prices["BD_TREASURY_SHORT"]
    qty = 95.0  # ~ $9,500 per order -> at most 1 can succeed with $15,000 cash + min_cash reserve

    def submit_order(i: int):
        trade = ProposedTrade(
            order_id=f"CONC-CLI003-{i}-{uuid.uuid4().hex[:6]}",
            client_id="CLI-003",
            month=0,
            symbol="BD_TREASURY_SHORT",
            action=TradeAction.BUY,
            quantity=qty,
            price=price,
            notional_value=qty * price,
            estimated_cost=qty * price * 0.001,
            reason="Concurrent spend stress test",
        )
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            client_prof = repo.get_client_profile("CLI-003")
            exec_ids = repo.get_executed_order_ids("CLI-003")
            _, rec = fresh_sim_service.orchestrator.execute_manual_trade_with_compliance(
                repo=repo,
                trade=trade,
                client=client_prof,
                market=market,
                executed_order_ids=exec_ids,
            )
            return rec.status.value

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(submit_order, range(10)))

    executed_count = sum(1 for r in results if r == "EXECUTED")
    assert executed_count <= 1

    with get_db_session() as session:
        repo = PortfolioRepository(session)
        row = repo.get_client_row("CLI-003")
        assert row.cash_balance >= 0.0


def test_adversarial_bearish_and_volatile_regimes_zero_breaches(fresh_sim_service):
    """Run full 50-client 24-month simulations under pure BEARISH and VOLATILE stress."""
    for regime in (MarketRegime.BEARISH, MarketRegime.VOLATILE):
        state = fresh_sim_service.run_synchronously(
            seed=108,
            horizon_months=24,
            market_regime=regime,
            client_count=50,
        )
        assert state["status"].value == "COMPLETED"
        breaches = fresh_sim_service.verify_zero_compliance_breaches()
        assert breaches["breach_count"] == 0, f"Breach in {regime}: {breaches['breaches']}"


def test_adversarial_unsuitable_order_barrage(fresh_sim_service):
    """Attempt 25 adversarial policy-violating trades across clients; all must be rejected."""
    market = fresh_sim_service.get_current_market_snapshot()
    with get_db_session() as session:
        repo = PortfolioRepository(session)
        clients = [repo.get_client_profile(r.client_id) for r in repo.list_client_rows()]

        for idx, client in enumerate(clients[:25]):
            assert client is not None
            before_cash = repo.get_client_row(client.client_id).cash_balance
            # Pick a restricted asset or massive unaffordable quantity
            symbol = client.restricted_assets[0] if client.restricted_assets else "ETF_SP500"
            qty = 10.0 if client.restricted_assets else 1_000_000.0
            trade = ProposedTrade(
                order_id=f"ADV-{client.client_id}-{idx}",
                client_id=client.client_id,
                month=0,
                symbol=symbol,
                action=TradeAction.BUY,
                quantity=qty,
                price=market.prices[symbol],
                notional_value=qty * market.prices[symbol],
                estimated_cost=qty * market.prices[symbol] * 0.001,
                reason="Adversarial breach attempt",
            )
            comp, rec = fresh_sim_service.orchestrator.execute_manual_trade_with_compliance(
                repo=repo,
                trade=trade,
                client=client,
                market=market,
                executed_order_ids=repo.get_executed_order_ids(client.client_id),
            )
            assert comp.approved is False
            assert rec.status.value == "REJECTED"
            assert repo.get_client_row(client.client_id).cash_balance == before_cash

    assert fresh_sim_service.verify_zero_compliance_breaches()["breach_count"] == 0
