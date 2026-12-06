"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api import routes_clients, routes_dashboard, routes_operations, routes_simulation
from src.core.config import get_settings
from src.core.exceptions import PortfolioSystemError
from src.core.logging_config import logger
from src.services.simulation_service import get_simulation_service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    sim = get_simulation_service()
    sim.ensure_initialized()
    logger.info("Autonomous Portfolio Management System initialized cleanly.")
    yield
    sim.stop_background()
    logger.info("Autonomous Portfolio Management System shutdown complete.")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Multi-Agent Autonomous Portfolio Management & Fail-Closed Compliance System",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(PortfolioSystemError)
    async def domain_exception_handler(_request: Request, exc: PortfolioSystemError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def generic_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled server exception: %s", exc)
        # Never expose internal stack traces or config details to frontend
        return JSONResponse(status_code=500, content={"detail": "Internal server error occurred."})

    app.include_router(routes_dashboard.router)
    app.include_router(routes_clients.router)
    app.include_router(routes_simulation.router)
    app.include_router(routes_operations.router)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": "apms-backend"}

    return app


app = create_app()
