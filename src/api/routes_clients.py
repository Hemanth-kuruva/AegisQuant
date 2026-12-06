"""Client management and per-client portfolio endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_portfolio_service
from src.core.exceptions import ClientNotFoundError
from src.models.schemas import ClientDetailResponse, ClientSummaryResponse
from src.services.portfolio_service import PortfolioService

router = APIRouter(prefix="/api/clients", tags=["Clients"])


@router.get("", response_model=List[ClientSummaryResponse])
def list_clients(
    risk_category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    svc: PortfolioService = Depends(get_portfolio_service),
):
    return svc.list_clients(risk_category=risk_category, search=search)


@router.get("/{client_id}", response_model=ClientDetailResponse)
def get_client_detail(
    client_id: str,
    svc: PortfolioService = Depends(get_portfolio_service),
):
    try:
        return svc.get_client_detail(client_id)
    except ClientNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
