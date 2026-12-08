"""Portfolio backtest request/response schemas. Values are full precision; clients round for display."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import SCHEMA_VERSION, ApiModel
from app.schemas.market_data import DateRange


class AllocationIn(ApiModel):
    symbol: str = Field(min_length=1, max_length=15)
    # Fraction of the portfolio (0.40 = 40%). Sign and total are checked by the service.
    weight: float = Field(allow_inf_nan=False)


class BacktestRequest(ApiModel):
    initial_capital_uah: float = Field(gt=0, allow_inf_nan=False)
    start_date: date
    end_date: date
    base_currency: Literal["UAH"] = "UAH"
    rebalancing_frequency: Literal["monthly"] = "monthly"
    allocations: list[AllocationIn] = Field(min_length=1, max_length=20)


class AllocationOut(ApiModel):
    symbol: str
    weight: float


class InitialExchangeRate(ApiModel):
    rate: float = Field(description="UAH per 1 USD")
    rate_date: date = Field(description="NBU date of the rate actually used")
    valuation_date: date = Field(description="Initial investment (first valuation) date")
    source: Literal["nbu"] = "nbu"


class RebalancingPolicy(ApiModel):
    frequency: Literal["monthly"] = "monthly"
    timing: Literal["close_of_first_nyse_trading_day"] = "close_of_first_nyse_trading_day"
    calendar: Literal["XNYS"] = "XNYS"
    commission_rate: float = 0.0


class BacktestMetadata(ApiModel):
    backtest_id: str
    methodology_version: str
    calculated_at: datetime
    requested_range: DateRange
    effective_range: DateRange
    base_currency: Literal["UAH"]
    initial_capital_uah: float
    initial_capital_usd: float
    initial_exchange_rate: InitialExchangeRate
    allocations: list[AllocationOut]
    rebalancing: RebalancingPolicy
    price_provider: str
    exchange_rate_provider: str


class PerformanceSummary(ApiModel):
    final_value_usd: float
    final_value_uah: float
    total_return_usd: float
    total_return_uah: float
    # F_T / F_0 - 1; (1 + total_return_uah) = (1 + total_return_usd) * (1 + exchange_rate_change).
    exchange_rate_change: float
    annualized_return_usd: float | None
    annualized_return_uah: float | None
    annualized_return_unavailable_reason: str | None
    valuation_count: int
    rebalancing_count: int


class ValuationPoint(ApiModel):
    date: date
    value_usd: float
    value_uah: float
    daily_return_usd: float | None  # null on the initial investment date
    daily_return_uah: float | None
    cumulative_return_usd: float
    cumulative_return_uah: float
    exchange_rate: float
    exchange_rate_date: date


class AssetContribution(ApiModel):
    symbol: str
    target_weight: float
    price_basis: Literal["adjusted_close", "close"]
    initial_value_usd: float
    ending_value_usd: float  # holdings after the last close (after a last-day rebalance, if any)
    ending_weight: float  # post-close weight, consistent with ending_value_usd
    profit_usd: float
    contribution_to_return_usd: float  # profit_usd / initial USD capital; sums to total_return_usd
    asset_price_return: float  # last / first aligned valuation price - 1


class RebalancingEvent(ApiModel):
    date: date
    value_usd_before: float
    value_usd_after: float
    previous_weights: list[AllocationOut]
    target_weights: list[AllocationOut]


BacktestWarningCode = Literal[
    "start_date_adjusted",
    "end_date_adjusted",
    "incomplete_session_excluded",
    "adjusted_close_unavailable",
    "stale_exchange_rate",
    "source_data_warning",
    "publication_time_unknown",
]


class BacktestWarning(ApiModel):
    code: BacktestWarningCode
    severity: Literal["info", "warning"]
    message: str
    symbol: str | None = None
    dates: list[date] = Field(default_factory=list)


class DataSource(ApiModel):
    kind: Literal["prices", "exchange_rate"]
    symbol: str
    provider: str
    price_basis: Literal["adjusted_close", "close", "official_rate"]
    alignment: str
    requested_range: DateRange
    actual_range: DateRange
    observation_count: int
    retrieved_at: datetime
    cache_hit: bool


class MaxDrawdownOut(ApiModel):
    max_drawdown: float  # <= 0, fraction of the running peak
    peak_date: date | None
    trough_date: date | None
    recovery_date: date | None  # first session at or above the peak value after the trough
    recovered: bool | None  # False: not recovered by the end of the period; None: no drawdown
    peak_to_trough_sessions: int | None
    trough_to_recovery_sessions: int | None
    trough_to_recovery_days: int | None
    peak_to_recovery_days: int | None


class RiskMetrics(ApiModel):
    currency: Literal["USD", "UAH"]
    period_count: int
    volatility: float | None
    sharpe_ratio: float | None
    sortino_ratio: float | None
    downside_deviation: float | None
    unavailable_reasons: dict[str, str]
    drawdown: MaxDrawdownOut


class DrawdownPoint(ApiModel):
    date: date
    value_usd: float
    peak_usd: float
    drawdown_usd: float
    value_uah: float
    peak_uah: float
    drawdown_uah: float


class RiskAssumptions(ApiModel):
    methodology_version: str
    return_frequency: Literal["daily_session"] = "daily_session"
    annualization_factor: int
    risk_free_rate: float
    minimum_acceptable_return: float
    volatility_ddof: Literal[1] = 1
    min_periods: int


class RiskAnalysis(ApiModel):
    assumptions: RiskAssumptions
    usd: RiskMetrics
    uah: RiskMetrics
    drawdown_series: list[DrawdownPoint]


class BacktestResponse(ApiModel):
    schema_version: Literal["1"] = SCHEMA_VERSION
    metadata: BacktestMetadata
    summary: PerformanceSummary
    time_series: list[ValuationPoint]
    contributions: list[AssetContribution]
    rebalancing_history: list[RebalancingEvent]
    warnings: list[BacktestWarning]
    data_sources: list[DataSource]
    risk: RiskAnalysis
