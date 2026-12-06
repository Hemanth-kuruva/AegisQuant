"""Agent monitoring, compliance audit, and trade execution endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_portfolio_service
from src.models.schemas import ComplianceSummaryResponse, ManualTradeRequest
from src.services.portfolio_service import PortfolioService
from src.simulation.market_data import ASSET_UNIVERSE

router = APIRouter(prefix="/api", tags=["Agents, Compliance & Trades"])


@router.get("/agents")
def get_agents(svc: PortfolioService = Depends(get_portfolio_service)):
    return svc.get_agents_status()


@router.get("/compliance", response_model=ComplianceSummaryResponse)
def get_compliance_summary(
    client_id: Optional[str] = Query(default=None),
    decision: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    svc: PortfolioService = Depends(get_portfolio_service),
):
    return svc.get_compliance_summary(client_id=client_id, decision=decision, limit=limit)


@router.get("/transactions")
def list_transactions(
    client_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    svc: PortfolioService = Depends(get_portfolio_service),
):
    return svc.get_transactions(client_id=client_id, status=status, limit=limit, offset=offset)


@router.post("/trades/execute")
def execute_manual_trade(
    req: ManualTradeRequest,
    svc: PortfolioService = Depends(get_portfolio_service),
):
    return svc.execute_manual_trade(req)


@router.get("/assets")
def list_assets():
    return [asset.model_dump() for asset in ASSET_UNIVERSE.values()]
