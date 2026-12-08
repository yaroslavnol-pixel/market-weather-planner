"""Historical backtest orchestration: validate -> calendar -> source data -> align -> engine -> schema.

All numbers come from app.domain.portfolio_engine; this module performs no arithmetic on results
beyond ratios of engine outputs. A failure at any step raises; partial results are never returned.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone

import numpy as np

from app.core.errors import NoDataError, ValidationAppError
from app.domain.calendar import TradingCalendar, XnysCalendar, first_sessions_of_months
from app.domain.portfolio_engine import annualized_return, run_backtest
from app.domain.risk import RiskResult, analyze
from app.policy import DEFAULT_POLICY, ModelingPolicy
from app.schemas.market_data import DateRange
from app.schemas.portfolio import (
    AllocationOut,
    AssetContribution,
    BacktestMetadata,
    BacktestRequest,
    BacktestResponse,
    BacktestWarning,
    DataSource,
    DrawdownPoint,
    InitialExchangeRate,
    MaxDrawdownOut,
    PerformanceSummary,
    RebalancingEvent,
    RebalancingPolicy,
    RiskAnalysis,
    RiskAssumptions,
    RiskMetrics,
    ValuationPoint,
)
from app.services.alignment import (
    CRYPTO_ALIGNMENT,
    FX_ALIGNMENT,
    US_ALIGNMENT,
    AssetSeries,
    align,
    source_date,
)
from app.services.asset_catalog import ASSET_CATALOG, find_asset
from app.services.market_data import MarketDataService


def validate_configuration(
    request: BacktestRequest, policy: ModelingPolicy = DEFAULT_POLICY
) -> list[tuple[str, float]]:
    """Returns (symbol, weight) pairs. Rejects invalid input; never repairs it."""
    symbols = [a.symbol for a in request.allocations]
    unsupported = [s for s in symbols if find_asset(s, ASSET_CATALOG) is None]
    if unsupported:
        raise ValidationAppError(
            "unsupported_symbol", "Some selected assets are not supported",
            {"unsupported": unsupported, "supported": [a.symbol for a in ASSET_CATALOG]},
        )
    duplicates = sorted({s for s in symbols if symbols.count(s) > 1})
    if duplicates:
        raise ValidationAppError(
            "invalid_allocation", "Each asset may appear only once", {"duplicates": duplicates}
        )
    negative = [a.symbol for a in request.allocations if a.weight < 0]
    if negative:
        raise ValidationAppError(
            "invalid_allocation", "Weights must be non-negative (long-only portfolio)", {"negative": negative}
        )
    if any(a.weight > 1 + policy.weight_sum_tolerance for a in request.allocations):
        raise ValidationAppError("invalid_allocation", "An asset weight cannot exceed 100%")
    total = math.fsum(a.weight for a in request.allocations)
    if abs(total - 1.0) > policy.weight_sum_tolerance:
        raise ValidationAppError(
            "invalid_allocation",
            f"Weights must sum to 1.0 (100%); received {total:.6f}. Weights are not normalized automatically",
            {"total_weight": total, "tolerance": policy.weight_sum_tolerance},
        )
    if request.start_date > request.end_date:
        raise ValidationAppError(
            "invalid_date_range", "start_date must not be later than end_date",
            {"start_date": request.start_date.isoformat(), "end_date": request.end_date.isoformat()},
        )
    # Only the floating-point residual inside the tolerance is removed, so holdings sum to the capital.
    return [(a.symbol, a.weight / total) for a in request.allocations]


class BacktestService:
    def __init__(
        self,
        market: MarketDataService,
        calendar: TradingCalendar | None = None,
        policy: ModelingPolicy = DEFAULT_POLICY,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.market = market
        self.calendar = calendar or XnysCalendar()
        self.policy = policy
        self._now = now or (lambda: datetime.now(timezone.utc))

    def _sessions(self, request: BacktestRequest, warnings: list[BacktestWarning]) -> list[date]:
        start, end = request.start_date, request.end_date
        if end > self.market.today():
            raise ValidationAppError(
                "invalid_date_range", "end_date must not be in the future", {"end_date": end.isoformat()}
            )
        span = (end - start).days + 1 + self.policy.fx_prefetch_days
        if span > self.market.settings.max_history_days:
            raise ValidationAppError(
                "date_range_too_large", "Requested date range is too large",
                {"days": span, "max_days": self.market.settings.max_history_days},
            )
        now = self._now()
        candidates = self.calendar.sessions(start, end)
        sessions = [s for s in candidates if self.calendar.session_close(s) <= now]
        if len(sessions) < len(candidates):
            warnings.append(BacktestWarning(
                code="incomplete_session_excluded", severity="info",
                message="Sessions that have not closed yet are excluded from the valuation calendar",
                dates=candidates[len(sessions):],
            ))
        if len(sessions) < 2:
            raise ValidationAppError(
                "insufficient_trading_sessions",
                "The period must contain at least two completed NYSE trading sessions",
                {"sessions": len(sessions), "start_date": start.isoformat(), "end_date": end.isoformat()},
            )
        if sessions[0] != start:
            warnings.append(BacktestWarning(
                code="start_date_adjusted", severity="info",
                message="start_date is not an NYSE session; the first session on or after it is used",
                dates=[sessions[0]],
            ))
        if sessions[-1] != end:
            warnings.append(BacktestWarning(
                code="end_date_adjusted", severity="info",
                message="end_date is not a completed NYSE session; the last session on or before it is used",
                dates=[sessions[-1]],
            ))
        return sessions

    def run(self, request: BacktestRequest) -> BacktestResponse:
        allocations = validate_configuration(request, self.policy)
        warnings: list[BacktestWarning] = [BacktestWarning(
            code="publication_time_unknown", severity="info", symbol="USD/UAH",
            message="NBU supplies the rate's effective date (exchangedate), not an independently verified "
                    "historical publication timestamp. Rates are selected by date, not asserted to be intraday point-in-time data.",
        )]
        sessions = self._sessions(request, warnings)
        first, last = sessions[0], sessions[-1]

        # One provider/cache request per asset and one for the exchange rate.
        series: list[AssetSeries] = []
        sources: list[DataSource] = []
        price_provider = ""
        for symbol, _ in allocations:
            asset = find_asset(symbol, ASSET_CATALOG)
            assert asset is not None  # validated above
            continuous = asset.asset_class == "crypto"
            lo, hi = source_date(first, continuous), source_date(last, continuous)
            try:
                history = self.market.price_history(symbol, lo, hi)
            except NoDataError as exc:
                raise ValidationAppError(
                    "missing_market_data",
                    "No price observations are available for an asset in the requested period",
                    {"missing": [{"symbol": symbol, "start_date": lo.isoformat(), "end_date": hi.isoformat()}]},
                ) from exc
            price_provider = history.provider
            series.append(AssetSeries(symbol, continuous, list(history.observations)))
            for w in history.warnings:
                warnings.append(BacktestWarning(
                    code="source_data_warning", severity="warning", symbol=symbol,
                    message=f"{w.code}: {w.message}", dates=list(w.dates[:20]),
                ))
            sources.append(DataSource(
                kind="prices", symbol=symbol, provider=history.provider,
                price_basis="close",  # replaced below once the basis is known
                alignment=CRYPTO_ALIGNMENT if continuous else US_ALIGNMENT,
                requested_range=history.requested_range, actual_range=history.actual_range,
                observation_count=history.observation_count, retrieved_at=history.retrieved_at,
                cache_hit=history.cache.hit,
            ))

        fx_start = first - timedelta(days=self.policy.fx_prefetch_days)
        fx_histories = []
        try:
            fx_histories.append(self.market.exchange_rate_history("USD", fx_start, last))
        except NoDataError:
            pass
        rates = [row for h in fx_histories for row in h.observations]
        if not any(row.date <= first for row in rates):
            # No overlapping downloads: widen only into the unqueried prehistory. Each window
            # stays within Version 5's max_history_days limit. No future rate can initialize holdings.
            older_start = first - timedelta(days=self.market.settings.max_history_days)
            older_end = fx_start - timedelta(days=1)
            try:
                older = self.market.exchange_rate_history("USD", older_start, older_end)
                fx_histories.insert(0, older)
                rates = list(older.observations) + rates
            except NoDataError:
                pass
        if not rates:
            raise ValidationAppError(
                "missing_exchange_rate", "No official NBU rate is available in the supported history window",
                {"valuation_date": first.isoformat(), "search_lookback_days": self.market.settings.max_history_days},
            )
        for history in fx_histories:
            for w in history.warnings:
                warnings.append(BacktestWarning(
                    code="source_data_warning", severity="warning", symbol="USD/UAH",
                    message=f"{w.code}: {w.message}", dates=list(w.dates[:20]),
                ))

        aligned = align(sessions, series, rates, self.policy.fx_stale_after_days)
        warnings.extend(aligned.warnings)
        sources = [s.model_copy(update={"price_basis": aligned.price_basis[s.symbol]}) for s in sources]
        for history in fx_histories:
            sources.append(DataSource(
                kind="exchange_rate", symbol="USD/UAH", provider=history.source, price_basis="official_rate",
                alignment=FX_ALIGNMENT, requested_range=history.requested_range, actual_range=history.actual_range,
                observation_count=history.observation_count, retrieved_at=history.retrieved_at, cache_hit=history.cache.hit,
            ))
        fx_provider = "nbu"

        symbols = [s for s, _ in allocations]
        weights = np.array([w for _, w in allocations], dtype=np.float64)
        # The initial allocation at `first` is not a rebalancing event.
        rebalance_dates = {d for d in first_sessions_of_months(self.calendar, first, last) if d != first}
        result = run_backtest(
            sessions, symbols, aligned.prices, aligned.fx_rates, weights,
            request.initial_capital_uah, rebalance_dates,
        )

        elapsed_days = (last - first).days
        ann_usd = ann_uah = None
        reason: str | None = None
        if elapsed_days >= self.policy.min_annualization_days:
            ann_usd = annualized_return(
                float(result.values_usd[0]), float(result.values_usd[-1]), elapsed_days, self.policy.days_per_year
            )
            ann_uah = annualized_return(
                float(result.values_uah[0]), float(result.values_uah[-1]), elapsed_days, self.policy.days_per_year
            )
        else:
            reason = (
                f"Period of {elapsed_days} calendar days is shorter than "
                f"{self.policy.min_annualization_days} days; annualizing it would not be meaningful"
            )

        def opt(x: float) -> float | None:
            return None if math.isnan(x) else float(x)

        def alloc(values) -> list[AllocationOut]:  # type: ignore[no-untyped-def]
            return [AllocationOut(symbol=s, weight=float(v)) for s, v in zip(symbols, values)]

        def risk_of(values: np.ndarray) -> RiskResult:
            return analyze(
                tuple(sessions), values,
                annualization_factor=self.policy.risk_annualization_factor,
                risk_free_rate=self.policy.risk_free_rate,
                minimum_acceptable_return=self.policy.minimum_acceptable_return,
                min_periods=self.policy.risk_min_periods,
            )

        risk_usd, risk_uah = risk_of(result.values_usd), risk_of(result.values_uah)

        def metrics(currency: str, rr: RiskResult) -> RiskMetrics:
            d = rr.drawdown
            return RiskMetrics(
                currency=currency, period_count=rr.period_count, volatility=rr.volatility,
                sharpe_ratio=rr.sharpe_ratio, sortino_ratio=rr.sortino_ratio,
                downside_deviation=rr.downside_deviation, unavailable_reasons=rr.unavailable_reasons,
                drawdown=MaxDrawdownOut(**d.__dict__),
            )

        return BacktestResponse(
            metadata=BacktestMetadata(
                backtest_id=uuid.uuid4().hex,
                methodology_version=self.policy.backtest_methodology_version,
                calculated_at=self._now(),
                requested_range=DateRange(start_date=request.start_date, end_date=request.end_date),
                effective_range=DateRange(start_date=first, end_date=last),
                base_currency=request.base_currency,
                initial_capital_uah=request.initial_capital_uah,
                initial_capital_usd=result.initial_capital_usd,
                initial_exchange_rate=InitialExchangeRate(
                    rate=float(aligned.fx_rates[0]), rate_date=aligned.fx_rate_dates[0], valuation_date=first
                ),
                allocations=alloc(weights),
                rebalancing=RebalancingPolicy(commission_rate=float(self.policy.transaction_commission_rate)),
                price_provider=price_provider,
                exchange_rate_provider=fx_provider,
            ),
            summary=PerformanceSummary(
                final_value_usd=float(result.values_usd[-1]),
                final_value_uah=float(result.values_uah[-1]),
                total_return_usd=float(result.cumulative_returns_usd[-1]),
                total_return_uah=float(result.cumulative_returns_uah[-1]),
                exchange_rate_change=float(aligned.fx_rates[-1] / aligned.fx_rates[0] - 1.0),
                annualized_return_usd=ann_usd,
                annualized_return_uah=ann_uah,
                annualized_return_unavailable_reason=reason,
                valuation_count=len(sessions),
                rebalancing_count=len(result.rebalances),
            ),
            time_series=[
                ValuationPoint(
                    date=d,
                    value_usd=float(result.values_usd[i]),
                    value_uah=float(result.values_uah[i]),
                    daily_return_usd=opt(result.daily_returns_usd[i]),
                    daily_return_uah=opt(result.daily_returns_uah[i]),
                    cumulative_return_usd=float(result.cumulative_returns_usd[i]),
                    cumulative_return_uah=float(result.cumulative_returns_uah[i]),
                    exchange_rate=float(aligned.fx_rates[i]),
                    exchange_rate_date=aligned.fx_rate_dates[i],
                )
                for i, d in enumerate(sessions)
            ],
            contributions=[
                AssetContribution(
                    symbol=s,
                    target_weight=float(weights[i]),
                    price_basis=aligned.price_basis[s],
                    initial_value_usd=float(result.initial_values_usd[i]),
                    ending_value_usd=float(result.ending_values_usd[i]),
                    ending_weight=float(result.ending_values_usd[i] / result.values_usd[-1]),
                    profit_usd=float(result.pnl_usd[i]),
                    contribution_to_return_usd=float(result.pnl_usd[i] / result.initial_capital_usd),
                    asset_price_return=float(aligned.prices[-1, i] / aligned.prices[0, i] - 1.0),
                )
                for i, s in enumerate(symbols)
            ],
            rebalancing_history=[
                RebalancingEvent(
                    date=e.date, value_usd_before=e.value_usd_before, value_usd_after=e.value_usd_after,
                    previous_weights=alloc(e.previous_weights), target_weights=alloc(e.target_weights),
                )
                for e in result.rebalances
            ],
            warnings=warnings,
            data_sources=sources,
            risk=RiskAnalysis(
                assumptions=RiskAssumptions(
                    methodology_version=self.policy.risk_methodology_version,
                    annualization_factor=self.policy.risk_annualization_factor,
                    risk_free_rate=self.policy.risk_free_rate,
                    minimum_acceptable_return=self.policy.minimum_acceptable_return,
                    min_periods=self.policy.risk_min_periods,
                ),
                usd=metrics("USD", risk_usd),
                uah=metrics("UAH", risk_uah),
                drawdown_series=[
                    DrawdownPoint(
                        date=d,
                        value_usd=float(result.values_usd[i]), peak_usd=float(risk_usd.running_peak[i]),
                        drawdown_usd=float(risk_usd.drawdowns[i]),
                        value_uah=float(result.values_uah[i]), peak_uah=float(risk_uah.running_peak[i]),
                        drawdown_uah=float(risk_uah.drawdowns[i]),
                    )
                    for i, d in enumerate(sessions)
                ],
            ),
        )
