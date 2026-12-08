"""Official NBU exchange rates (bank.gov.ua). No forward fill, no unofficial fallback."""

from __future__ import annotations

import math
from datetime import date, datetime, timezone
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.errors import ProviderError, ProviderTimeoutError
from app.providers.base import RateFetch
from app.schemas.market_data import ExchangeRateObservation
from app.services.data_quality import sort_and_deduplicate, warning_if


def _parse_nbu_date(value: Any) -> date:
    if not isinstance(value, str):
        raise ValueError("exchangedate is not a string")
    return datetime.strptime(value.strip(), "%d.%m.%Y").date()


class NbuExchangeRateProvider:
    provider_id = "nbu"

    def __init__(self, base_url: str, timeout: float, transport: httpx.BaseTransport | None = None) -> None:
        self._base_url = base_url
        self._timeout = timeout
        self._transport = transport

    def fetch_rates(self, currency: str, start: date, end: date) -> RateFetch:
        params = {
            "start": start.strftime("%Y%m%d"),
            "end": end.strftime("%Y%m%d"),
            "valcode": currency.lower(),
            "sort": "exchangedate",
            "order": "asc",
            "json": "",
        }
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.get(self._base_url, params=params)
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("NBU did not respond in time") from exc
        except httpx.HTTPError as exc:
            raise ProviderError("provider_unreachable", "NBU could not be reached") from exc
        if response.status_code >= 400:
            raise ProviderError("provider_http_error", "NBU returned an error", {"status": response.status_code})
        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderError("provider_malformed_response", "NBU returned invalid JSON") from exc
        if not isinstance(payload, list):
            raise ProviderError("provider_malformed_response", "NBU payload is not a list")

        retrieved_at = datetime.now(timezone.utc)
        rows: list[ExchangeRateObservation] = []
        invalid: list[date] = []
        outside: list[date] = []
        for item in payload:
            if not isinstance(item, dict):
                raise ProviderError("provider_malformed_response", "NBU row is not an object")
            try:
                day = _parse_nbu_date(item.get("exchangedate"))
            except ValueError as exc:
                raise ProviderError("provider_malformed_response", "NBU row has an invalid date") from exc
            if str(item.get("cc", "")).upper() != currency.upper():
                raise ProviderError(
                    "provider_unexpected_currency", "NBU returned a different currency", {"cc": item.get("cc")}
                )
            if day < start or day > end:
                outside.append(day)
                continue
            raw_rate = item.get("rate_per_unit")
            if raw_rate is None:
                rate, units = item.get("rate"), item.get("units", 1)
                raw_rate = rate / units if isinstance(rate, (int, float)) and isinstance(units, (int, float)) and units else None
            if not isinstance(raw_rate, (int, float)) or isinstance(raw_rate, bool) or not math.isfinite(raw_rate):
                invalid.append(day)
                continue
            try:
                rows.append(
                    ExchangeRateObservation(
                        date=day, currency_code="USD", rate=float(raw_rate), retrieved_at=retrieved_at
                    )
                )
            except ValidationError:
                invalid.append(day)

        observations, dup_warnings = sort_and_deduplicate(
            rows, key=lambda r: r.date, same=lambda a, b: a.rate == b.rate
        )
        warnings = [
            *warning_if("invalid_observation", "NBU rows with invalid rates were excluded", invalid),
            *warning_if("out_of_range_observation", "Rows outside the requested range were dropped", outside),
            *dup_warnings,
        ]
        return RateFetch(observations, warnings)
