"""FastAPI application factory: source data, historical backtesting and Monte Carlo stress testing."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import router as v1_router
from app.core.config import API_PREFIX, APP_VERSION, Settings
from app.core.errors import register_exception_handlers
from app.services.backtest import BacktestService
from app.services.market_data import MarketDataService
from app.services.stress_test import StressTestService
from app.utils.request_id import RequestIdMiddleware


def create_app(
    settings: Settings | None = None,
    market_data: MarketDataService | None = None,
    backtest: BacktestService | None = None,
    stress_test: StressTestService | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(
        title="Portfolio Financial Engine",
        version=APP_VERSION,
        description="Health, system status, asset catalog, historical source data (Yahoo Finance prices, NBU USD/UAH), historical portfolio backtesting with risk and drawdown analytics, and Monte Carlo stress testing (VaR / CVaR in USD and UAH). Also supports shared-snapshot strategy comparison, hypothetical instant shocks, and a preliminary realized-profit tax estimate for 2025. No tax filing, crypto taxation or crisis replay.",
    )
    app.state.settings = settings
    app.state.market_data = market_data or MarketDataService.from_settings(settings)
    app.state.backtest = backtest or BacktestService(app.state.market_data)
    app.state.stress_test = stress_test or StressTestService(app.state.market_data)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.frontend_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    register_exception_handlers(app)
    app.include_router(v1_router, prefix=API_PREFIX)
    return app


app = create_app()
