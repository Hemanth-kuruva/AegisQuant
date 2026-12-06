"""Simulation lifecycle manager supporting start, pause, resume, reset, and invariant verification."""

from datetime import datetime, timezone
import json
import threading
import time
from typing import Dict, List, Optional, Set

from src.agents.orchestrator import MonthStepMetrics, OrchestratorAgent
from src.core.config import get_settings
from src.core.logging_config import logger
from src.database.base import get_db_session, init_db
from src.database.repository import PortfolioRepository
from src.models.enums import MarketRegime, SimulationStatus, TradeAction
from src.portfolio.optimizer import is_asset_suitable_for_client
from src.services.client_generator import generate_synthetic_clients
from src.simulation.market_data import ASSET_UNIVERSE, MarketDataGenerator
from src.utils.locks import ClientLockManager


class SimulationService:
    """Thread-safe controller for the 50-client, 24-month autonomous simulation."""

    def __init__(self) -> None:
        self._control_lock = threading.Lock()
        self._pause_event = threading.Event()
        self._pause_event.set()  # set = not paused
        self._stop_requested = False
        self._worker_thread: Optional[threading.Thread] = None

        self.lock_manager = ClientLockManager()
        self.orchestrator = OrchestratorAgent(lock_manager=self.lock_manager)
        self._market_gen: Optional[MarketDataGenerator] = None
        self._executed_order_ids: Set[str] = set()
        self.last_run_metrics: List[MonthStepMetrics] = []

    def ensure_initialized(self) -> None:
        """Initialize DB schema and seed 50 clients at month 0 if database is empty."""
        init_db()
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            clients = repo.list_client_rows()
            if not clients:
                settings = get_settings()
                self._reset_unlocked(
                    repo=repo,
                    seed=settings.default_random_seed,
                    horizon_months=settings.default_horizon_months,
                    market_regime=MarketRegime(settings.default_market_regime),
                    client_count=settings.default_client_count,
                )
            else:
                run = repo.get_or_create_simulation_run()
                self._executed_order_ids = repo.get_executed_order_ids()
                if self._market_gen is None or self._market_gen.seed != run.seed:
                    self._market_gen = MarketDataGenerator(
                        seed=run.seed,
                        horizon_months=run.horizon_months,
                        regime=MarketRegime(run.market_regime),
                    )

    def _reset_unlocked(
        self,
        repo: PortfolioRepository,
        seed: int,
        horizon_months: int,
        market_regime: MarketRegime,
        client_count: int,
    ) -> None:
        repo.reset_all_data()
        clients = generate_synthetic_clients(count=client_count, seed=seed)
        repo.create_clients(clients)
        self._market_gen = MarketDataGenerator(
            seed=seed,
            horizon_months=horizon_months,
            regime=market_regime,
        )
        self._executed_order_ids = set()
        self.last_run_metrics = []
        repo.update_simulation_run(
            status=SimulationStatus.IDLE,
            current_month=0,
            seed=seed,
            market_regime=market_regime,
            horizon_months=horizon_months,
            client_count=client_count,
            started_at=None,
            completed_at=None,
            execution_time_seconds=0.0,
            last_error="",
        )
        # Execute Month 0 initial portfolio deployment
        m0_metrics = self.orchestrator.process_month(
            repo=repo,
            market_gen=self._market_gen,
            month=0,
            executed_order_ids=self._executed_order_ids,
        )
        self.last_run_metrics.append(m0_metrics)

    def reset(
        self,
        seed: Optional[int] = None,
        horizon_months: Optional[int] = None,
        market_regime: Optional[MarketRegime] = None,
        client_count: Optional[int] = None,
    ) -> Dict[str, object]:
        """Stop any active background run and reset simulation cleanly to Month 0."""
        self.stop_background()
        settings = get_settings()
        s = settings.default_random_seed if seed is None else seed
        h = settings.default_horizon_months if horizon_months is None else horizon_months
        r = MarketRegime(settings.default_market_regime) if market_regime is None else market_regime
        c = settings.default_client_count if client_count is None else client_count

        with self._control_lock:
            with get_db_session() as session:
                repo = PortfolioRepository(session)
                self._reset_unlocked(repo, s, h, r, c)
                run = repo.get_or_create_simulation_run()
                return {
                    "status": run.status,
                    "seed": run.seed,
                    "market_regime": run.market_regime,
                    "current_month": run.current_month,
                    "horizon_months": run.horizon_months,
                    "client_count": run.client_count,
                }

    def start_background(
        self,
        seed: int = 42,
        horizon_months: int = 24,
        market_regime: MarketRegime = MarketRegime.MIXED,
        client_count: int = 50,
        step_delay_ms: int = 0,
    ) -> Dict[str, object]:
        """Reset with requested parameters and launch 24-month simulation asynchronously."""
        self.reset(
            seed=seed,
            horizon_months=horizon_months,
            market_regime=market_regime,
            client_count=client_count,
        )
        self._stop_requested = False
        self._pause_event.set()

        with get_db_session() as session:
            repo = PortfolioRepository(session)
            repo.update_simulation_run(
                status=SimulationStatus.RUNNING,
                started_at=datetime.now(timezone.utc),
                last_error="",
            )

        self._worker_thread = threading.Thread(
            target=self._run_loop,
            args=(horizon_months, step_delay_ms),
            daemon=True,
            name="apms-sim-worker",
        )
        self._worker_thread.start()
        return self.get_state()

    def run_synchronously(
        self,
        seed: int = 42,
        horizon_months: int = 24,
        market_regime: MarketRegime = MarketRegime.MIXED,
        client_count: int = 50,
    ) -> Dict[str, object]:
        """Run full simulation synchronously (used by benchmarks, CLI, and automated tests)."""
        self.reset(
            seed=seed,
            horizon_months=horizon_months,
            market_regime=market_regime,
            client_count=client_count,
        )
        self._stop_requested = False
        self._pause_event.set()

        with get_db_session() as session:
            repo = PortfolioRepository(session)
            repo.update_simulation_run(
                status=SimulationStatus.RUNNING,
                started_at=datetime.now(timezone.utc),
                last_error="",
            )

        self._run_loop(horizon_months=horizon_months, step_delay_ms=0)
        return self.get_state()

    def _run_loop(self, horizon_months: int, step_delay_ms: int) -> None:
        t_start = time.perf_counter()
        try:
            for month in range(1, horizon_months + 1):
                if self._stop_requested:
                    return
                self._pause_event.wait()
                if self._stop_requested:
                    return

                with self._control_lock:
                    assert self._market_gen is not None
                    with get_db_session() as session:
                        repo = PortfolioRepository(session)
                        step_metrics = self.orchestrator.process_month(
                            repo=repo,
                            market_gen=self._market_gen,
                            month=month,
                            executed_order_ids=self._executed_order_ids,
                        )
                        self.last_run_metrics.append(step_metrics)
                        repo.update_simulation_run(
                            current_month=month,
                            status=SimulationStatus.RUNNING,
                            execution_time_seconds=round(time.perf_counter() - t_start, 4),
                        )

                if step_delay_ms > 0:
                    time.sleep(step_delay_ms / 1000.0)

            elapsed = round(time.perf_counter() - t_start, 4)
            with get_db_session() as session:
                repo = PortfolioRepository(session)
                repo.update_simulation_run(
                    status=SimulationStatus.COMPLETED,
                    current_month=horizon_months,
                    completed_at=datetime.now(timezone.utc),
                    execution_time_seconds=elapsed,
                )
            logger.info("Simulation completed %d months in %.3fs", horizon_months, elapsed)
        except Exception as exc:
            logger.exception("Simulation error: %s", exc)
            with get_db_session() as session:
                repo = PortfolioRepository(session)
                repo.update_simulation_run(
                    status=SimulationStatus.ERROR,
                    last_error=str(exc),
                )

    def pause(self) -> Dict[str, object]:
        self._pause_event.clear()
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            run = repo.get_or_create_simulation_run()
            if run.status == SimulationStatus.RUNNING.value:
                repo.update_simulation_run(status=SimulationStatus.PAUSED)
        return self.get_state()

    def resume(self) -> Dict[str, object]:
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            run = repo.get_or_create_simulation_run()
            if run.status == SimulationStatus.PAUSED.value:
                repo.update_simulation_run(status=SimulationStatus.RUNNING)
        self._pause_event.set()
        return self.get_state()

    def stop_background(self) -> None:
        self._stop_requested = True
        self._pause_event.set()
        if self._worker_thread is not None and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=5.0)
        self._worker_thread = None

    def get_state(self) -> Dict[str, object]:
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            run = repo.get_or_create_simulation_run()
            return {
                "status": SimulationStatus(run.status),
                "seed": run.seed,
                "market_regime": MarketRegime(run.market_regime),
                "current_month": run.current_month,
                "horizon_months": run.horizon_months,
                "client_count": run.client_count,
                "started_at": run.started_at,
                "completed_at": run.completed_at,
                "execution_time_seconds": run.execution_time_seconds,
                "last_error": run.last_error or None,
            }

    def get_current_market_snapshot(self):
        self.ensure_initialized()
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            run = repo.get_or_create_simulation_run()
            assert self._market_gen is not None
            snap, _ = self.orchestrator.market_agent.analyze_market(
                self._market_gen, run.current_month
            )
            return snap

    def verify_zero_compliance_breaches(self) -> Dict[str, object]:
        """Empirically verify database state for any executed compliance breach."""
        breaches: List[str] = []
        with get_db_session() as session:
            repo = PortfolioRepository(session)
            clients = {c.client_id: repo.get_client_profile(c.client_id) for c in repo.list_client_rows()}
            for c_row in repo.list_client_rows():
                profile = clients[c_row.client_id]
                assert profile is not None
                if c_row.cash_balance < -1e-6:
                    breaches.append(f"{c_row.client_id}: negative cash {c_row.cash_balance}")

                holdings = repo.get_client_holdings(c_row.client_id)
                for sym, qty in holdings.items():
                    if qty < -1e-8:
                        breaches.append(f"{c_row.client_id}: negative holding {sym}={qty}")
                    if qty > 1e-8:
                        ok, reason = is_asset_suitable_for_client(profile, sym)
                        if not ok:
                            breaches.append(f"{c_row.client_id}: holds unsuitable asset {sym} ({reason})")

                snaps = repo.get_client_snapshots(c_row.client_id)
                for s in snaps:
                    weights = json.loads(s.weights_json)
                    w_sum = sum(weights.values())
                    if abs(w_sum - 1.0) > 1e-3:
                        breaches.append(
                            f"{c_row.client_id} M{s.month}: weight sum {w_sum:.6f} != 1.0"
                        )

            txs, _ = repo.list_transactions(limit=50000)
            for tx in txs:
                if tx.status == "EXECUTED" and tx.compliance_decision != "APPROVED":
                    breaches.append(f"Transaction {tx.transaction_id} executed without APPROVED compliance")

        return {"breach_count": len(breaches), "breaches": breaches}


_simulation_service: Optional[SimulationService] = None


def get_simulation_service() -> SimulationService:
    global _simulation_service
    if _simulation_service is None:
        _simulation_service = SimulationService()
    return _simulation_service
