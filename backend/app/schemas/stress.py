"""Monte Carlo stress-test request/response schemas. Values are full precision; clients round for display.

Simulated outcomes describe a statistical model of the past; they are not predictions or guarantees.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.policy import DEFAULT_POLICY
from app.schemas.common import SCHEMA_VERSION, ApiModel
from app.schemas.market_data import DateRange
from app.schemas.portfolio import AllocationIn, AllocationOut, DataSource, InitialExchangeRate, RebalancingPolicy

FX_FACTOR = "USD/UAH"


class StressTestRequest(ApiModel):
    allocations: list[AllocationIn] = Field(min_length=1, max_length=20)
    initial_capital_uah: float = Field(gt=0, allow_inf_nan=False)
    # Estimation window for the historical statistics. Omitted end: the latest available session.
    # Omitted start: five years before the end.
    estimation_start: date | None = None
    estimation_end: date | None = None
    # Upper limits are enforced by the service (422 stress_limit_exceeded), never reduced silently.
    simulations: int = Field(default=DEFAULT_POLICY.monte_carlo_simulations, ge=1)
    horizon_sessions: int = Field(default=DEFAULT_POLICY.forecast_horizon_trading_days, ge=1)
    confidence: float = Field(default=float(DEFAULT_POLICY.confidence_level), gt=0, lt=1)
    # Optional seed for reproducibility; when omitted one is generated and returned.
    seed: int | None = Field(default=None, ge=0, le=2_147_483_647)


class StressWarning(ApiModel):
    code: str
    severity: Literal["info", "warning"]
    message: str
    symbol: str | None = None
    dates: list[date] = Field(default_factory=list)
    details: dict[str, float] | None = None


class StressLimits(ApiModel):
    max_simulations: int
    max_horizon_sessions: int
    min_observations: int
    max_elements: int
    requested_elements: int = Field(description="simulations * horizon_sessions * (assets + 1)")


class StressMetadata(ApiModel):
    stress_test_id: str
    model_version: str
    calculated_at: datetime
    seed: int
    seed_generated: bool
    simulations: int
    horizon_sessions: int
    confidence: float
    requested_estimation_range: DateRange = Field(description="Window that was asked for (defaults applied)")
    estimation_range: DateRange = Field(description="First and last session actually used")
    observation_count: int = Field(description="Complete daily return observations used for every factor")
    starting_session: date = Field(description="Last valid session of the estimation window (t0)")
    horizon_end_session: date
    initial_capital_uah: float
    initial_capital_usd: float
    initial_exchange_rate: InitialExchangeRate
    allocations: list[AllocationOut]
    rebalancing: RebalancingPolicy
    rebalancing_count: int = Field(description="Rebalancing sessions inside the simulated horizon")
    price_provider: str
    exchange_rate_provider: str
    limits: StressLimits


class FactorCoverage(ApiModel):
    factor: str
    kind: Literal["asset_price", "exchange_rate"]
    price_basis: Literal["adjusted_close", "close", "official_rate"]
    alignment: str
    sessions_expected: int
    sessions_available: int
    missing_count: int
    missing_dates: list[date] = Field(description="At most the first 20 missing sessions")
    coverage_ratio: float
    first_available_session: date | None
    last_available_session: date | None
    # Exchange rate only: sessions valued with an earlier published NBU rate (no rate dated that day).
    carried_forward_sessions: int | None = None


class StressCoverage(ApiModel):
    candidate_sessions: int = Field(description="Completed XNYS sessions in the requested window")
    common_sessions: int = Field(description="Sessions where every factor has an observation")
    excluded_sessions: int
    excluded_dates: list[date] = Field(description="At most the first 20 excluded sessions")
    return_observations: int
    factors: list[FactorCoverage]


class CovarianceCorrectionOut(ApiModel):
    min_eigenvalue_original: float
    min_eigenvalue_corrected: float
    max_eigenvalue: float
    eigenvalue_floor: float
    correction_norm: float = Field(description="Frobenius norm of corrected minus original covariance")


class FactorModel(ApiModel):
    distribution: Literal["multivariate_normal_log_returns"] = "multivariate_normal_log_returns"
    correlation_method: Literal["cholesky"] = "cholesky"
    random_generator: Literal["numpy.random.default_rng (PCG64)"] = "numpy.random.default_rng (PCG64)"
    covariance_ddof: Literal[1] = 1
    factors: list[str]
    mean_daily_log_return: list[float]
    daily_volatility: list[float]
    correlation: list[list[float]]
    covariance_correction: CovarianceCorrectionOut | None = None


class PercentileSeries(ApiModel):
    percentile: float
    usd: list[float]
    uah: list[float]


class PercentilePaths(ApiModel):
    # Index 0 is the historical starting session; the remaining dates are future XNYS sessions.
    dates: list[date]
    series: list[PercentileSeries]


class PercentileValue(ApiModel):
    percentile: float
    value: float


class Histogram(ApiModel):
    bin_edges: list[float]
    counts: list[int]


class DistributionOut(ApiModel):
    currency: Literal["USD", "UAH"]
    count: int
    mean: float
    std: float = Field(description="Sample standard deviation (ddof = 1)")
    minimum: float
    maximum: float
    percentiles: list[PercentileValue]
    histogram: Histogram


class LossDistributionOut(DistributionOut):
    # Loss = initial value - final value; positive = loss, negative = gain.
    probability_of_loss: float = Field(description="Share of simulations that end below the initial value")


class TailRiskOut(ApiModel):
    currency: Literal["USD", "UAH"]
    confidence: float
    initial_value: float
    var: float = Field(description="Loss amount at the confidence level; positive = loss")
    cvar: float = Field(description="Mean loss of simulations with loss >= VaR")
    var_return: float = Field(description="var / initial value")
    cvar_return: float = Field(description="cvar / initial value")
    tail_count: int = Field(description="Simulations with loss >= VaR")


class AttributionOut(ApiModel):
    scope: Literal["all_simulations", "uah_tail"]
    simulation_count: int
    price_contribution_uah: float
    fx_contribution_uah: float
    interaction_contribution_uah: float
    total_pnl_uah: float = Field(description="Sum of the three contributions = mean UAH profit or loss")
    mean_asset_return: float
    mean_fx_return: float


class StressResults(ApiModel):
    percentile_paths: PercentilePaths
    final_value_usd: DistributionOut
    final_value_uah: DistributionOut
    loss_usd: LossDistributionOut
    loss_uah: LossDistributionOut
    tail_risk_usd: TailRiskOut
    tail_risk_uah: TailRiskOut
    # Mean over all simulations and over the UAH tail (loss_uah >= VaR_uah). For the tail,
    # total_pnl_uah = -tail_risk_uah.cvar.
    attribution_average: AttributionOut
    attribution_tail: AttributionOut


class MethodologyNote(ApiModel):
    code: str
    message: str


class StressMethodology(ApiModel):
    summary: str
    quantile_method: Literal["linear"] = "linear"
    loss_convention: Literal["initial_minus_final_positive_is_loss"] = "initial_minus_final_positive_is_loss"
    limitations: list[MethodologyNote]


class StressTestResponse(ApiModel):
    schema_version: Literal["1"] = SCHEMA_VERSION
    metadata: StressMetadata
    coverage: StressCoverage
    model: FactorModel
    results: StressResults
    warnings: list[StressWarning]
    data_sources: list[DataSource]
    methodology: StressMethodology
