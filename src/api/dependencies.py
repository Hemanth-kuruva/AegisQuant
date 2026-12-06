"""FastAPI dependency providers."""

from src.services.portfolio_service import PortfolioService
from src.services.simulation_service import SimulationService, get_simulation_service


def get_sim_service() -> SimulationService:
    return get_simulation_service()


def get_portfolio_service() -> PortfolioService:
    return PortfolioService()
