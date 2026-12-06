"""One-command end-to-end sample evaluation runner (50 clients x 24 months)."""

import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models.enums import MarketRegime
from src.services.portfolio_service import PortfolioService
from src.services.simulation_service import get_simulation_service


def main() -> None:
    sim = get_simulation_service()
    sim.ensure_initialized()
    print("[APMS] Running 50-client, 24-month evaluation simulation (seed=42, regime=mixed)...")
    state = sim.run_synchronously(
        seed=42,
        horizon_months=24,
        market_regime=MarketRegime.MIXED,
        client_count=50,
    )
    svc = PortfolioService()
    summary = svc.get_dashboard_summary()
    breaches = sim.verify_zero_compliance_breaches()

    output = {
        "status": state["status"].value,
        "execution_time_seconds": state["execution_time_seconds"],
        "active_clients": summary.active_clients,
        "months_simulated": summary.current_month,
        "initial_aum": summary.initial_total_aum,
        "ending_aum": summary.total_aum,
        "total_return_pct": summary.total_return_pct,
        "executed_transactions": summary.executed_transactions,
        "rejected_transactions": summary.rejected_transactions,
        "compliance_breach_count": breaches["breach_count"],
    }
    print(json.dumps(output, indent=2))
    assert breaches["breach_count"] == 0, f"Compliance breach detected: {breaches}"


if __name__ == "__main__":
    main()
