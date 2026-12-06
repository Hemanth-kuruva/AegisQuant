"""Repeatable benchmark suite measuring 50-client, 24-month performance and latency."""

import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time
import psutil

# Ensure project root is importable
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database.base import reset_db_engine
from src.models.enums import MarketRegime
from src.services.portfolio_service import PortfolioService
from src.services.simulation_service import SimulationService


def run_benchmark(seed: int = 42, regime: MarketRegime = MarketRegime.MIXED) -> dict:
    db_path = ROOT_DIR / "data" / "benchmark_temp.db"
    if db_path.exists():
        db_path.unlink()

    reset_db_engine(f"sqlite:///{db_path.as_posix()}")

    process = psutil.Process(os.getpid())
    mem_before_mb = process.memory_info().rss / (1024 * 1024)

    sim = SimulationService()
    t0 = time.perf_counter()
    state = sim.run_synchronously(
        seed=seed,
        horizon_months=24,
        market_regime=regime,
        client_count=50,
    )
    total_wall_s = time.perf_counter() - t0
    mem_after_mb = process.memory_info().rss / (1024 * 1024)

    comp_latencies = [lat for m in sim.last_run_metrics for lat in m.compliance_latency_ms]
    exec_latencies = [lat for m in sim.last_run_metrics for lat in m.execution_latency_ms]

    svc = PortfolioService()
    # Rebind portfolio service to same sim
    svc.sim = sim
    summary = svc.get_dashboard_summary()
    analytics = svc.get_portfolio_analytics()
    breach_report = sim.verify_zero_compliance_breaches()

    sharpes = [p["sharpe_ratio"] for p in analytics["risk_return_scatter"]]
    drawdowns = [p["max_drawdown_pct"] for p in analytics["risk_return_scatter"]]

    report = {
        "machine": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "cpu_count": os.cpu_count(),
        },
        "simulation_parameters": {
            "clients": 50,
            "horizon_months": 24,
            "seed": seed,
            "market_regime": regime.value,
            "three_minute_limit_seconds": 180.0,
        },
        "execution_metrics": {
            "total_wall_time_seconds": round(total_wall_s, 4),
            "within_three_minute_target": total_wall_s < 180.0,
            "clients_processed": state["client_count"],
            "months_completed": state["current_month"],
            "transactions_evaluated": summary.executed_transactions + summary.rejected_transactions,
            "approved_executed_trades": summary.executed_transactions,
            "rejected_trades": summary.rejected_transactions,
            "compliance_breaches": breach_report["breach_count"],
            "mean_compliance_latency_ms": round(statistics.mean(comp_latencies), 4) if comp_latencies else 0.0,
            "p95_compliance_latency_ms": round(sorted(comp_latencies)[int(0.95 * len(comp_latencies))], 4) if comp_latencies else 0.0,
            "mean_execution_latency_ms": round(statistics.mean(exec_latencies), 4) if exec_latencies else 0.0,
            "rss_memory_before_mb": round(mem_before_mb, 2),
            "rss_memory_after_mb": round(mem_after_mb, 2),
        },
        "portfolio_outcomes": {
            "initial_total_aum": summary.initial_total_aum,
            "ending_total_aum": summary.total_aum,
            "total_return_pct": summary.total_return_pct,
            "average_sharpe_ratio": round(statistics.mean(sharpes), 4) if sharpes else 0.0,
            "average_max_drawdown_pct": round(statistics.mean(drawdowns), 4) if drawdowns else 0.0,
            "worst_client_max_drawdown_pct": round(max(drawdowns), 4) if drawdowns else 0.0,
            "category_summary": analytics["category_summary"],
        },
    }

    reports_dir = ROOT_DIR / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    out_file = reports_dir / "benchmark_report.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Clean up temporary benchmark DB
    if db_path.exists():
        try:
            db_path.unlink()
        except OSError:
            pass

    return report


if __name__ == "__main__":
    result = run_benchmark()
    print(json.dumps(result, indent=2))
