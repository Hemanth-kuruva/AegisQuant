"""Integration tests for full 50-client 24-month simulation, isolation, and FastAPI endpoints."""

from fastapi.testclient import TestClient

from src.main import create_app
from src.models.enums import MarketRegime, SimulationStatus


def test_full_50_client_24_month_simulation_zero_breaches(fresh_sim_service):
    state = fresh_sim_service.run_synchronously(
        seed=42,
        horizon_months=24,
        market_regime=MarketRegime.MIXED,
        client_count=50,
    )
    assert state["status"] == SimulationStatus.COMPLETED
    assert state["current_month"] == 24
    assert state["client_count"] == 50
    assert state["execution_time_seconds"] is not None
    assert state["execution_time_seconds"] < 180.0  # Well under 3-minute requirement

    breaches = fresh_sim_service.verify_zero_compliance_breaches()
    assert breaches["breach_count"] == 0, f"Breaches found: {breaches['breaches']}"


def test_multi_client_isolation(fresh_sim_service):
    """Mutating/trading for CLI-001 must never affect CLI-002's cash, holdings, or restrictions."""
    app = create_app()
    with TestClient(app) as client:
        c2_before = client.get("/api/clients/CLI-002").json()
        # Submit an order on CLI-001
        res = client.post(
            "/api/trades/execute",
            json={
                "client_id": "CLI-001",
                "symbol": "BD_TREASURY_SHORT",
                "action": "BUY",
                "quantity": 5.0,
                "reason": "Isolation test trade on CLI-001",
            },
        )
        assert res.status_code == 200
        c2_after = client.get("/api/clients/CLI-002").json()
        assert c2_before["cash_balance"] == c2_after["cash_balance"]
        assert c2_before["holdings"] == c2_after["holdings"]


def test_fastapi_endpoints_end_to_end(isolated_db):
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200

        # Run full 50-client 24-month sync simulation via API
        sim_res = client.post(
            "/api/simulation/run-sync",
            json={
                "seed": 42,
                "horizon_months": 24,
                "market_regime": "mixed",
                "client_count": 50,
                "step_delay_ms": 0,
            },
        )
        assert sim_res.status_code == 200
        sim_body = sim_res.json()
        assert sim_body["status"] == "COMPLETED"
        assert sim_body["current_month"] == 24

        dash = client.get("/api/dashboard/summary")
        assert dash.status_code == 200
        d = dash.json()
        assert d["active_clients"] == 50
        assert d["compliance_breach_count"] == 0
        assert d["executed_transactions"] > 0
        assert len(d["performance_series"]) == 25  # Month 0..24

        clients_list = client.get("/api/clients").json()
        assert len(clients_list) == 50

        c_detail = client.get("/api/clients/CLI-001")
        assert c_detail.status_code == 200
        assert len(c_detail.json()["performance_history"]) == 25

        assert client.get("/api/clients/NON_EXISTENT").status_code == 404

        agents = client.get("/api/agents").json()
        assert len(agents["agents"]) == 8

        # Attempt unsuitable trade on conservative client CLI-001 -> must be rejected cleanly
        bad_trade = client.post(
            "/api/trades/execute",
            json={
                "client_id": "CLI-001",
                "symbol": "EQ_EMERGING",
                "action": "BUY",
                "quantity": 25.0,
                "reason": "API unsuitable trade check",
            },
        )
        assert bad_trade.status_code == 200
        bt_json = bad_trade.json()
        assert bt_json["compliance"]["approved"] is False
        assert bt_json["transaction"]["status"] == "REJECTED"

        comp = client.get("/api/compliance").json()
        assert comp["compliance_breaches"] == 0
        assert comp["rejected_count"] >= 1

        txs = client.get("/api/transactions").json()
        assert txs["total"] > 0

        analytics = client.get("/api/analytics/overview").json()
        assert len(analytics["risk_return_scatter"]) == 50
