"""Simulation lifecycle control endpoints."""

from fastapi import APIRouter, Depends

from src.api.dependencies import get_sim_service
from src.models.schemas import SimulationStartRequest, SimulationStateResponse
from src.services.simulation_service import SimulationService

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


@router.get("/status", response_model=SimulationStateResponse)
def get_simulation_status(sim: SimulationService = Depends(get_sim_service)):
    sim.ensure_initialized()
    return sim.get_state()


@router.post("/start", response_model=SimulationStateResponse)
def start_simulation(
    req: SimulationStartRequest,
    sim: SimulationService = Depends(get_sim_service),
):
    return sim.start_background(
        seed=req.seed,
        horizon_months=req.horizon_months,
        market_regime=req.market_regime,
        client_count=req.client_count,
        step_delay_ms=req.step_delay_ms,
    )


@router.post("/run-sync", response_model=SimulationStateResponse)
def run_simulation_sync(
    req: SimulationStartRequest,
    sim: SimulationService = Depends(get_sim_service),
):
    return sim.run_synchronously(
        seed=req.seed,
        horizon_months=req.horizon_months,
        market_regime=req.market_regime,
        client_count=req.client_count,
    )


@router.post("/pause", response_model=SimulationStateResponse)
def pause_simulation(sim: SimulationService = Depends(get_sim_service)):
    return sim.pause()


@router.post("/resume", response_model=SimulationStateResponse)
def resume_simulation(sim: SimulationService = Depends(get_sim_service)):
    return sim.resume()


@router.post("/reset", response_model=SimulationStateResponse)
def reset_simulation(
    req: SimulationStartRequest | None = None,
    sim: SimulationService = Depends(get_sim_service),
):
    if req is None:
        return sim.reset()
    return sim.reset(
        seed=req.seed,
        horizon_months=req.horizon_months,
        market_regime=req.market_regime,
        client_count=req.client_count,
    )
