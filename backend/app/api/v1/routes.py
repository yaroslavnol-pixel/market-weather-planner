"""HTTP layer only: validate, delegate to services, return schemas."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import get_backtest, get_market_data, get_settings, get_stress_test
from app.core.config import Settings
from app.schemas.assets import SYMBOL_PATTERN, AssetCatalogResponse, AssetOut
from app.schemas.common import ErrorResponse
from app.schemas.health import HealthResponse
from app.schemas.portfolio import BacktestRequest, BacktestResponse
from app.schemas.market_data import ExchangeRateHistoryResponse, MarketDataHistoryResponse
from app.schemas.stress import StressTestRequest, StressTestResponse
from app.schemas.system import SystemStatusResponse
from app.services import asset_catalog, system_status
from app.services.backtest import BacktestService
from app.services.market_data import MarketDataService
from app.services.stress_test import StressTestService

router = APIRouter()
_errors = {422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}}


@router.get("/health", response_model=HealthResponse, tags=["Infrastructure"])
def health() -> HealthResponse:
    return system_status.health()


@router.get(
    "/system/status", response_model=SystemStatusResponse, tags=["Infrastructure"], responses=_errors
)
def get_system_status(
    settings: Annotated[Settings, Depends(get_settings)],
    market: Annotated[MarketDataService, Depends(get_market_data)],
) -> SystemStatusResponse:
    return system_status.system_status(settings, market.health)


@router.get("/assets", response_model=AssetCatalogResponse, tags=["Assets"], responses=_errors)
def list_assets() -> AssetCatalogResponse:
    return asset_catalog.list_assets()


@router.get(
    "/assets/{symbol}",
    response_model=AssetOut,
    tags=["Assets"],
    responses={404: {"model": ErrorResponse}, **_errors},
)
def get_asset(
    symbol: Annotated[str, Path(pattern=SYMBOL_PATTERN, max_length=15)],
) -> AssetOut:
    return asset_catalog.get_asset(symbol)


_provider_errors = {
    404: {"model": ErrorResponse}, 502: {"model": ErrorResponse},
    503: {"model": ErrorResponse}, 504: {"model": ErrorResponse}, **_errors,
}


@router.get(
    "/market-data/history",
    response_model=MarketDataHistoryResponse,
    tags=["Market data"],
    responses=_provider_errors,
)
def market_data_history(
    market: Annotated[MarketDataService, Depends(get_market_data)],
    symbol: Annotated[str, Query(pattern=SYMBOL_PATTERN, max_length=15)],
    start_date: date,
    end_date: date,
) -> MarketDataHistoryResponse:
    return market.price_history(symbol, start_date, end_date)


@router.get(
    "/exchange-rates/history",
    response_model=ExchangeRateHistoryResponse,
    tags=["Market data"],
    responses=_provider_errors,
)
def exchange_rate_history(
    market: Annotated[MarketDataService, Depends(get_market_data)],
    currency: Annotated[str, Query(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")],
    start_date: date,
    end_date: date,
) -> ExchangeRateHistoryResponse:
    return market.exchange_rate_history(currency, start_date, end_date)


@router.post(
    "/portfolio/backtest",
    response_model=BacktestResponse,
    tags=["Portfolio"],
    responses=_provider_errors,
)
def portfolio_backtest(
    request: BacktestRequest,
    backtest: Annotated[BacktestService, Depends(get_backtest)],
) -> BacktestResponse:
    return backtest.run(request)


@router.post(
    "/portfolio/stress-test",
    response_model=StressTestResponse,
    tags=["Portfolio"],
    responses=_provider_errors,
)
def portfolio_stress_test(
    request: StressTestRequest,
    stress: Annotated[StressTestService, Depends(get_stress_test)],
) -> StressTestResponse:
    return stress.run(request)


# Additive analysis contracts; the historical and Monte Carlo APIs are preserved.
from app.schemas.analysis import TaxEstimateRequest, TaxEstimateResponse, ScenarioRequest, ScenarioResponse
from app.domain.tax import estimate_realized_tax
from app.services.scenario import analyze_scenario

@router.post("/portfolio/tax-estimate", response_model=TaxEstimateResponse, tags=["Tax"], responses=_errors)
def portfolio_tax_estimate(request: TaxEstimateRequest) -> TaxEstimateResponse:
    return estimate_realized_tax(request)

@router.post("/portfolio/scenario", response_model=ScenarioResponse, tags=["Portfolio"], responses=_provider_errors)
def portfolio_scenario(request: ScenarioRequest, backtest: Annotated[BacktestService, Depends(get_backtest)]) -> ScenarioResponse:
    return analyze_scenario(request, backtest)

from app.schemas.analysis import ComparisonRequest
from app.services.comparison import compare_strategies

@router.post("/portfolio/compare", response_model=list[BacktestResponse], tags=["Portfolio"], responses=_provider_errors)
def portfolio_compare(request: ComparisonRequest, backtest: Annotated[BacktestService, Depends(get_backtest)]) -> list[BacktestResponse]:
    return compare_strategies(request.portfolios, backtest)
