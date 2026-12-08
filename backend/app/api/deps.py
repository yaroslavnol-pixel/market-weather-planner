from fastapi import Request

from app.core.config import Settings
from app.services.backtest import BacktestService
from app.services.market_data import MarketDataService
from app.services.stress_test import StressTestService


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_market_data(request: Request) -> MarketDataService:
    return request.app.state.market_data


def get_backtest(request: Request) -> BacktestService:
    return request.app.state.backtest


def get_stress_test(request: Request) -> StressTestService:
    return request.app.state.stress_test
