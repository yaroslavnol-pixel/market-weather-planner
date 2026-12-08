"""Yahoo Finance daily history via the public chart API (the endpoint yfinance itself uses)."""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from pydantic import ValidationError

from app.core.errors import NoDataError, ProviderError, ProviderTimeoutError
from app.providers.base import PriceFetch
from app.schemas.market_data import PriceObservation, QualityWarning
from app.services.data_quality import sort_and_deduplicate, warning_if

_HEADERS = {"User-Agent": "Mozilla/5.0 (portfolio-financial-engine)", "Accept": "application/json"}


def _num(values: list[Any] | None, i: int) -> float | None:
    if values is None or i >= len(values):
        return None
    v = values[i]
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


class YahooFinanceProvider:
    provider_id = "yahoo_finance"

    def __init__(self, base_url: str, timeout: float, transport: httpx.BaseTransport | None = None) -> None:
        self._base_url = base_url
        self._timeout = timeout
        self._transport = transport

    def _get(self, provider_symbol: str, start: date, end: date) -> dict[str, Any]:
        period1 = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp())
        end_next = end + timedelta(days=1)  # period2 is exclusive
        period2 = int(datetime(end_next.year, end_next.month, end_next.day, tzinfo=timezone.utc).timestamp())
        params = {
            "period1": period1,
            "period2": period2,
            "interval": "1d",
            "includeAdjustedClose": "true",
            "events": "div,splits",
        }
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport, headers=_HEADERS) as client:
                response = client.get(f"{self._base_url}/{provider_symbol}", params=params)
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("Yahoo Finance did not respond in time") from exc
        except httpx.HTTPError as exc:
            raise ProviderError("provider_unreachable", "Yahoo Finance could not be reached") from exc

        if response.status_code == 404:
            raise NoDataError("Yahoo Finance has no data for this symbol", {"symbol": provider_symbol})
        if response.status_code >= 400:
            raise ProviderError(
                "provider_http_error", "Yahoo Finance returned an error", {"status": response.status_code}
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderError("provider_malformed_response", "Yahoo Finance returned invalid JSON") from exc
        if not isinstance(payload, dict):
            raise ProviderError("provider_malformed_response", "Unexpected Yahoo Finance payload")
        return payload

    def fetch_daily_prices(self, symbol: str, provider_symbol: str, start: date, end: date) -> PriceFetch:
        payload = self._get(provider_symbol, start, end)
        retrieved_at = datetime.now(timezone.utc)
        chart = payload.get("chart")
        if not isinstance(chart, dict):
            raise ProviderError("provider_malformed_response", "Missing 'chart' in Yahoo Finance payload")
        if chart.get("error"):
            raise NoDataError("Yahoo Finance reported no data for this request", {"symbol": provider_symbol})
        results = chart.get("result")
        if not isinstance(results, list) or not results or not isinstance(results[0], dict):
            raise ProviderError("provider_malformed_response", "Missing chart result")
        result = results[0]
        meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
        currency = meta.get("currency")
        if currency != "USD":
            raise ProviderError(
                "provider_unexpected_currency", "Yahoo Finance quoted an unexpected currency", {"currency": currency}
            )
        timestamps = result.get("timestamp")
        if timestamps is None:
            return PriceFetch([], [])  # no trading days in range
        indicators = result.get("indicators")
        try:
            quote = indicators["quote"][0]  # type: ignore[index]
        except (TypeError, KeyError, IndexError) as exc:
            raise ProviderError("provider_malformed_response", "Missing quote indicators") from exc
        if not isinstance(timestamps, list) or not isinstance(quote, dict):
            raise ProviderError("provider_malformed_response", "Malformed timestamp or quote arrays")
        adj_block = (indicators.get("adjclose") or [{}]) if isinstance(indicators, dict) else [{}]
        adjclose = adj_block[0].get("adjclose") if adj_block and isinstance(adj_block[0], dict) else None

        tz_name = meta.get("exchangeTimezoneName") or "UTC"
        try:
            tz = ZoneInfo(str(tz_name))
        except (ZoneInfoNotFoundError, ValueError):
            tz = timezone.utc

        incomplete: list[date] = []
        invalid: list[date] = []
        bad_adj: list[date] = []
        outside: list[date] = []
        rows: list[PriceObservation] = []
        for i, ts in enumerate(timestamps):
            if not isinstance(ts, (int, float)) or isinstance(ts, bool):
                raise ProviderError("provider_malformed_response", "Non-numeric timestamp")
            # The bar's trading date in the exchange's own timezone (original date preserved).
            day = datetime.fromtimestamp(ts, tz=tz).date()
            if day < start or day > end:
                outside.append(day)
                continue
            o, h, l, c = (_num(quote.get(k), i) for k in ("open", "high", "low", "close"))
            if o is None or h is None or l is None or c is None:
                incomplete.append(day)
                continue
            adj = _num(adjclose, i)
            if adj is not None and (not math.isfinite(adj) or adj <= 0):
                bad_adj.append(day)
                adj = None
            vol = _num(quote.get("volume"), i)
            volume = int(vol) if vol is not None and math.isfinite(vol) and vol >= 0 else None
            try:
                rows.append(
                    PriceObservation(
                        symbol=symbol, date=day, open=o, high=h, low=l, close=c,
                        adjusted_close=adj, volume=volume, currency="USD",
                        provider=self.provider_id, retrieved_at=retrieved_at,
                    )
                )
            except ValidationError:
                invalid.append(day)

        observations, dup_warnings = sort_and_deduplicate(
            rows,
            key=lambda r: r.date,
            same=lambda a, b: a.model_dump(exclude={"retrieved_at"}) == b.model_dump(exclude={"retrieved_at"}),
        )
        warnings: list[QualityWarning] = [
            *warning_if("incomplete_observation", "Rows with missing OHLC values were excluded, not filled", incomplete),
            *warning_if("invalid_observation", "Rows with invalid prices were excluded", invalid),
            *warning_if("invalid_adjusted_close", "Invalid adjusted close set to null", bad_adj),
            *warning_if("out_of_range_observation", "Rows outside the requested range were dropped", outside),
            *dup_warnings,
        ]
        return PriceFetch(observations, warnings)
