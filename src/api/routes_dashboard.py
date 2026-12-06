"""Dashboard and portfolio analytics endpoints."""

from fastapi import APIRouter, Depends

from src.api.dependencies import get_portfolio_service
from src.models.schemas import DashboardSummaryResponse
from src.services.portfolio_service import PortfolioService

router = APIRouter(prefix="/api", tags=["Dashboard & Analytics"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(svc: PortfolioService = Depends(get_portfolio_service)):
    return svc.get_dashboard_summary()


@router.get("/analytics/overview")
def get_analytics_overview(svc: PortfolioService = Depends(get_portfolio_service)):
    return svc.get_portfolio_analytics()
