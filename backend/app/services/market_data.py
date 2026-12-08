"""Orchestrates validation, cache and providers for historical source data."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.core.config import Settings
from app.core.errors import (
    NoDataError,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderTimeoutError,
    ValidationAppError,
)
from app.providers.base import ExchangeRateProvider, PriceHistoryProvider
from app.providers.nbu import NbuExchangeRateProvider
from app.providers.yahoo import YahooFinanceProvider
from app.schemas.market_data import (
    CacheInfo,
    DateRange,
    ExchangeRateHistoryResponse,
    ExchangeRateObservation,
    MarketDataHistoryResponse,
    PriceObservation,
    QualityWarning,
)
from app.services.asset_catalog import ASSET_CATALOG, find_asset, to_out
from app.services.provider_health import ProviderHealth
from app.utils.file_cache import CacheKey, FileCache

SUPPORTED_FX_CURRENCIES = ("USD",)


class MarketDataService:
    def __init__(
        self,
        settings: Settings,
        price_provider: PriceHistoryProvider | None,
        fx_provider: ExchangeRateProvider | None,
        cache: FileCache,
        health: ProviderHealth | None = None,
        today: date | None = None,
    ) -> None:
        self.settings = settings
        self.price_provider = price_provider
        self.fx_provider = fx_provider
        self.cache = cache
        self.health = health or ProviderHealth()
        self._today = today

    @classmethod
    def from_settings(cls, settings: Settings) -> MarketDataService:
        price = (
            YahooFinanceProvider(settings.yahoo_chart_url, settings.provider_timeout_seconds)
            if settings.market_data_provider == "yahoo_finance"
            else None
        )
        fx = (
            NbuExchangeRateProvider(settings.nbu_exchange_url, settings.provider_timeout_seconds)
            if settings.nbu_enabled
            else None
        )
        cache = FileCache(settings.cache_dir, settings.cache_ttl_seconds, settings.cache_enabled)
        return cls(settings, price, fx, cache)

    def today(self) -> date:
        return self._today or datetime.now(timezone.utc).date()

    def _validate_range(self, start: date, end: date) -> None:
        if start > end:
            raise ValidationAppError(
                "invalid_date_range", "start_date must not be later than end_date",
                {"start_date": start.isoformat(), "end_date": end.isoformat()},
            )
        if end > self.today():
            raise ValidationAppError(
                "invalid_date_range", "end_date must not be in the future", {"end_date": end.isoformat()}
            )
        span = (end - start).days + 1
        if span > self.settings.max_history_days:
            raise ValidationAppError(
                "date_range_too_large", "Requested date range is too large",
                {"days": span, "max_days": self.settings.max_history_days},
            )

    def _call(self, provider_id: str, fn):  # type: ignore[no-untyped-def]
        try:
            result = fn()
        except (ProviderError, ProviderTimeoutError):
            self.health.record(provider_id, ok=False)
            raise
        except NoDataError:
            self.health.record(provider_id, ok=True)  # provider answered
            raise
        self.health.record(provider_id, ok=True)
        return result

    def price_history(self, symbol: str, start: date, end: date) -> MarketDataHistoryResponse:
        asset = find_asset(symbol, ASSET_CATALOG)
        if asset is None:
            raise ValidationAppError("unsupported_symbol", f"Symbol '{symbol}' is not supported", {"symbol": symbol})
        self._validate_range(start, end)
        provider = self.price_provider
        if provider is None:
            raise ProviderNotConfiguredError("Market data provider is not configured")
        if asset.provider_id != provider.provider_id:
            raise ProviderNotConfiguredError(
                "No configured provider serves this asset", {"provider_id": asset.provider_id}
            )

        key = CacheKey("prices", provider.provider_id, asset.symbol, start.isoformat(), end.isoformat())
        # Today's bar can still be provisional. Never persist or reuse it.
        cacheable = end < self.today()
        entry = self.cache.get(key) if cacheable else None
        if entry is not None:
            try:
                observations = [PriceObservation.model_validate(o) for o in entry.payload["observations"]]
                if not observations:
                    raise ValueError("cached observations are empty")
                warnings = [QualityWarning.model_validate(w) for w in entry.payload["warnings"]]
                retrieved_at = datetime.fromisoformat(entry.payload["retrieved_at"])
                cache_info = CacheInfo(hit=True, cached_at=entry.cached_at)
            except (KeyError, TypeError, ValueError):
                entry = None
        if entry is None:
            fetch = self._call(
                provider.provider_id,
                lambda: provider.fetch_daily_prices(asset.symbol, asset.provider_symbol, start, end),
            )
            observations, warnings = fetch.observations, fetch.warnings
            retrieved_at = observations[0].retrieved_at if observations else datetime.now(timezone.utc)
            if not observations:
                raise NoDataError(
                    "No observations available for this symbol and date range",
                    {"symbol": asset.symbol, "start_date": start.isoformat(), "end_date": end.isoformat()},
                )
            cached_at = self.cache.put(key, {
                "observations": [o.model_dump(mode="json") for o in observations],
                "warnings": [w.model_dump(mode="json") for w in warnings],
                "retrieved_at": retrieved_at.isoformat(),
            }) if cacheable else None
            cache_info = CacheInfo(hit=False, cached_at=cached_at)

        return MarketDataHistoryResponse(
            symbol=asset.symbol,
            asset=to_out(asset),
            provider=provider.provider_id,
            requested_range=DateRange(start_date=start, end_date=end),
            actual_range=DateRange(start_date=observations[0].date, end_date=observations[-1].date),
            observation_count=len(observations),
            data_status="partial" if warnings else "complete",
            warnings=warnings,
            retrieved_at=retrieved_at,
            cache=cache_info,
            observations=observations,
        )

    def exchange_rate_history(self, currency: str, start: date, end: date) -> ExchangeRateHistoryResponse:
        code = currency.upper()
        if code not in SUPPORTED_FX_CURRENCIES:
            raise ValidationAppError(
                "unsupported_currency", f"Currency '{currency}' is not supported",
                {"currency": currency, "supported": list(SUPPORTED_FX_CURRENCIES)},
            )
        self._validate_range(start, end)
        provider = self.fx_provider
        if provider is None:
            raise ProviderNotConfiguredError("NBU exchange-rate provider is disabled")

        key = CacheKey("fx", provider.provider_id, code, start.isoformat(), end.isoformat())
        entry = self.cache.get(key)
        if entry is not None:
            try:
                observations = [ExchangeRateObservation.model_validate(o) for o in entry.payload["observations"]]
                if not observations:
                    raise ValueError("cached observations are empty")
                warnings = [QualityWarning.model_validate(w) for w in entry.payload["warnings"]]
                retrieved_at = datetime.fromisoformat(entry.payload["retrieved_at"])
                cache_info = CacheInfo(hit=True, cached_at=entry.cached_at)
            except (KeyError, TypeError, ValueError):
                entry = None
        if entry is None:
            fetch = self._call(provider.provider_id, lambda: provider.fetch_rates(code, start, end))
            observations, warnings = fetch.observations, fetch.warnings
            if not observations:
                raise NoDataError(
                    "NBU returned no exchange rates for this range",
                    {"currency": code, "start_date": start.isoformat(), "end_date": end.isoformat()},
                )
            retrieved_at = observations[0].retrieved_at
            cached_at = self.cache.put(key, {
                "observations": [o.model_dump(mode="json") for o in observations],
                "warnings": [w.model_dump(mode="json") for w in warnings],
                "retrieved_at": retrieved_at.isoformat(),
            })
            cache_info = CacheInfo(hit=False, cached_at=cached_at)

        return ExchangeRateHistoryResponse(
            currency="USD",
            requested_range=DateRange(start_date=start, end_date=end),
            actual_range=DateRange(start_date=observations[0].date, end_date=observations[-1].date),
            observation_count=len(observations),
            data_status="partial" if warnings else "complete",
            warnings=warnings,
            retrieved_at=retrieved_at,
            cache=cache_info,
            observations=observations,
        )


__all__ = ["MarketDataService", "SUPPORTED_FX_CURRENCIES"]
