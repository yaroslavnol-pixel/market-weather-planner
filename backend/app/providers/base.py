"""Market-data provider contracts and registry."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from app.schemas.market_data import ExchangeRateObservation, PriceObservation, QualityWarning


@dataclass(frozen=True)
class PriceFetch:
    """Normalized, validated provider output. Never filled or interpolated."""

    observations: list[PriceObservation]
    warnings: list[QualityWarning]


@dataclass(frozen=True)
class RateFetch:
    observations: list[ExchangeRateObservation]
    warnings: list[QualityWarning]


class PriceHistoryProvider(Protocol):
    """Daily OHLC with raw and adjusted close, original trading dates, past-only."""

    provider_id: str

    def fetch_daily_prices(
        self, symbol: str, provider_symbol: str, start: date, end: date
    ) -> PriceFetch: ...


class ExchangeRateProvider(Protocol):
    """Official UAH per unit of currency, keyed by the published rate date; no forward fill."""

    provider_id: str

    def fetch_rates(self, currency: str, start: date, end: date) -> RateFetch: ...


@dataclass(frozen=True)
class ProviderInfo:
    id: str
    name: str


PROVIDERS: tuple[ProviderInfo, ...] = (
    ProviderInfo("yahoo_finance", "Yahoo Finance (chart API)"),
    ProviderInfo("nbu", "National Bank of Ukraine exchange rates"),
)
