"""Normalized source-data schemas (internal format and API responses)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.assets import AssetOut
from app.schemas.common import SCHEMA_VERSION, ApiModel



class DateRange(ApiModel):
    start_date: date
    end_date: date


class QualityWarning(ApiModel):
    code: Literal[
        "incomplete_observation",
        "invalid_observation",
        "duplicate_date",
        "invalid_adjusted_close",
        "out_of_range_observation",
    ]
    message: str
    dates: list[date] = Field(default_factory=list)


class PriceObservation(ApiModel):
    symbol: str
    date: date
    open: float = Field(gt=0, allow_inf_nan=False)
    high: float = Field(gt=0, allow_inf_nan=False)
    low: float = Field(gt=0, allow_inf_nan=False)
    close: float = Field(gt=0, allow_inf_nan=False)
    # Split/dividend adjusted, for total-return analysis only; not an executable price.
    adjusted_close: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    volume: int | None = Field(default=None, ge=0)
    currency: Literal["USD"]
    provider: str
    retrieved_at: datetime

    @model_validator(mode="after")
    def _ohlc_consistent(self) -> PriceObservation:
        if self.high < self.low:
            raise ValueError("high is below low")
        tol = 1e-6 * self.high
        for name in ("open", "close"):
            v = getattr(self, name)
            if v > self.high + tol or v < self.low - tol:
                raise ValueError(f"{name} outside the high/low range")
        return self


class ExchangeRateObservation(ApiModel):
    date: date  # the NBU exchange-rate date (exchangedate), preserved as published
    currency_code: Literal["USD"]
    rate: float = Field(gt=0, allow_inf_nan=False, description="UAH per 1 unit of currency")
    source: Literal["nbu"] = "nbu"
    retrieved_at: datetime


class CacheInfo(ApiModel):
    hit: bool
    cached_at: datetime | None = None


DataStatus = Literal["complete", "partial"]


class MarketDataHistoryResponse(ApiModel):
    schema_version: Literal["1"] = SCHEMA_VERSION
    symbol: str
    asset: AssetOut
    provider: str
    requested_range: DateRange
    actual_range: DateRange
    observation_count: int
    data_status: DataStatus
    warnings: list[QualityWarning]
    retrieved_at: datetime
    cache: CacheInfo
    observations: list[PriceObservation]


class ExchangeRateHistoryResponse(ApiModel):
    schema_version: Literal["1"] = SCHEMA_VERSION
    currency: Literal["USD"]
    base_currency: Literal["UAH"] = "UAH"
    source: Literal["nbu"] = "nbu"
    requested_range: DateRange
    actual_range: DateRange
    observation_count: int
    data_status: DataStatus
    warnings: list[QualityWarning]
    retrieved_at: datetime
    cache: CacheInfo
    observations: list[ExchangeRateObservation]
