"""Pytest configuration and isolated temporary SQLite database fixtures."""

import tempfile
from pathlib import Path
import pytest

from src.database.base import reset_db_engine
import src.services.simulation_service as sim_mod
from src.services.simulation_service import SimulationService


@pytest.fixture()
def isolated_db(tmp_path: Path):
    """Create an isolated temporary SQLite DB per test."""
    db_file = tmp_path / "test_portfolio.db"
    sim_mod._simulation_service = None
    reset_db_engine(f"sqlite:///{db_file.as_posix()}")
    yield db_file
    if sim_mod._simulation_service is not None:
        sim_mod._simulation_service.stop_background()
        sim_mod._simulation_service = None


@pytest.fixture()
def fresh_sim_service(isolated_db):
    """Return a clean SimulationService bound to an isolated database."""
    svc = SimulationService()
    svc.ensure_initialized()
    return svc
