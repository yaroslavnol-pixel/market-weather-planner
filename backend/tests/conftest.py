"""Shared fixtures: mocked provider transports, no network access."""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx
import pytest

from app.core.config import Settings
from app.providers.nbu import NbuExchangeRateProvider
from app.providers.yahoo import YahooFinanceProvider
from app.services.market_data import MarketDataService
from app.utils.file_cache import FileCache

TODAY = date(2024, 12, 31)


def ts(y: int, m: int, d: int, hour: int = 14, minute: int = 30) -> int:
    """Yahoo daily bars for US ETFs are stamped at the 09:30 New York open (14:30 UTC in winter)."""
    return int(datetime(y, m, d, hour, minute, tzinfo=timezone.utc).timestamp())


def yahoo_payload(
    timestamps: list[int],
    o: list[Any], h: list[Any], l: list[Any], c: list[Any],
    adj: list[Any] | None = None, vol: list[Any] | None = None,
    tz: str = "America/New_York", currency: str = "USD",
) -> dict[str, Any]:
    return {
        "chart": {
            "result": [{
                "meta": {"currency": currency, "symbol": "SPY", "exchangeTimezoneName": tz},
                "timestamp": timestamps,
                "indicators": {
                    "quote": [{"open": o, "high": h, "low": l, "close": c, "volume": vol or [1000] * len(c)}],
                    "adjclose": [{"adjclose": adj if adj is not None else c}],
                },
            }],
            "error": None,
        }
    }


def nbu_row(d: str, rate: float, cc: str = "USD") -> dict[str, Any]:
    return {"exchangedate": d, "r030": 840, "cc": cc, "rate": rate, "units": 1, "rate_per_unit": rate}


Handler = Callable[[httpx.Request], httpx.Response]


class Calls:
    def __init__(self, handler: Handler) -> None:
        self.handler = handler
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.handler(request)


@pytest.fixture
def make_service(tmp_path: Path):
    def _make(
        yahoo: Handler | None = None,
        nbu: Handler | None = None,
        cache_ttl: int = 3600,
        cache_dir: Path | None = None,
        **settings_overrides: Any,
    ) -> tuple[MarketDataService, Calls, Calls]:
        ycalls = Calls(yahoo or (lambda r: httpx.Response(500)))
        ncalls = Calls(nbu or (lambda r: httpx.Response(500)))
        settings = Settings(cache_dir=cache_dir or tmp_path, cache_ttl_seconds=cache_ttl, **settings_overrides)
        price = YahooFinanceProvider("https://yahoo.test/chart", 2, transport=httpx.MockTransport(ycalls))
        fx = NbuExchangeRateProvider("https://nbu.test/exchange", 2, transport=httpx.MockTransport(ncalls))
        cache = FileCache(settings.cache_dir, settings.cache_ttl_seconds, settings.cache_enabled)
        svc = MarketDataService(settings, price, fx, cache, today=TODAY)
        return svc, ycalls, ncalls

    return _make
