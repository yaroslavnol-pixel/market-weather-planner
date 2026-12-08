"""Monte Carlo stress-test orchestration: validate -> limits -> source data -> coverage -> align
-> factor statistics -> simulation -> tail risk -> schema.

Every number comes from app.domain.monte_carlo and app.domain.tail_risk. Source data, validation
and alignment are the existing ones (MarketDataService, services.alignment). A failure at any
step raises a structured error; no partial, demo or filled-in result is ever returned.
"""

from __future__ import annotations

import secrets
import uuid
from bisect import bisect_right
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone

import numpy as np

from app.core.errors import NoDataError, ValidationAppError
from app.domain.calendar import TradingCalendar, XnysCalendar, first_sessions_of_months
from app.domain.monte_carlo import (
    StressModelError,
    cholesky_factor,
    estimate_statistics,
    log_returns,
    percentile_paths,
    simulate_portfolio,
)
from app.domain.portfolio_engine import convert_uah_to_usd
from app.domain.session_projection import ProjectedXnysCalendar
from app.domain.tail_risk import Attribution, Distribution, TailRisk, currency_attribution, losses, summarize, tail_risk
from app.policy import DEFAULT_POLICY, ModelingPolicy
from app.schemas.market_data import DateRange, ExchangeRateObservation
from app.schemas.portfolio import (
    AllocationOut,
    BacktestRequest,
    DataSource,
    InitialExchangeRate,
    RebalancingPolicy,
)
from app.schemas.stress import (
    FX_FACTOR,
    AttributionOut,
    CovarianceCorrectionOut,
    DistributionOut,
    FactorCoverage,
    FactorModel,
    Histogram,
    LossDistributionOut,
    MethodologyNote,
    PercentilePaths,
    PercentileSeries,
    PercentileValue,
    StressCoverage,
    StressLimits,
    StressMetadata,
    StressMethodology,
    StressResults,
    StressTestRequest,
    StressTestResponse,
    StressWarning,
    TailRiskOut,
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
from app.services.backtest import validate_configuration
from app.services.market_data import MarketDataService

_MAX_DATES = 20

LIMITATIONS: tuple[tuple[str, str], ...] = (
    ("not_a_forecast",
     "Simulated outcomes illustrate a statistical model fitted to past data. They are not predictions, "
     "guarantees or a maximum possible loss."),
    ("normal_distribution",
     "Daily log returns are modeled as jointly normal. Real markets have fatter tails, so extreme events "
     "and losses may be underestimated."),
    ("volatile_assets",
     "BTC and other highly volatile assets show jumps and volatility clustering that the normal model "
     "does not represent adequately."),
    ("crisis_correlations",
     "Correlations are constant in the model, while in financial crises they tend to rise and "
     "diversification weakens."),
    ("stationarity",
     "Means, volatilities and correlations estimated from the historical window are assumed to stay "
     "unchanged over the whole simulated horizon."),
    ("nbu_reference_rate",
     "NBU exchange rates are official reference rates, not necessarily rates at which currency can "
     "actually be bought or sold. The simulated rate is a stochastic factor, not a forecast of NBU policy."),
    ("future_sessions",
     "Future sessions follow the published NYSE holiday rules; closures announced later are unknown."),
)


def years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def rebalance_mask(calendar: TradingCalendar, path_dates: list[date]) -> np.ndarray:
    """True on first-session-of-month dates after the starting session (same rule as the backtest)."""
    firsts = set(first_sessions_of_months(calendar, path_dates[0], path_dates[-1]))
    return np.array([i > 0 and d in firsts for i, d in enumerate(path_dates)], dtype=bool)


class StressTestService:
    def __init__(
        self,
        market: MarketDataService,
        calendar: TradingCalendar | None = None,
        policy: ModelingPolicy = DEFAULT_POLICY,
        now: Callable[[], datetime] | None = None,
        projection: ProjectedXnysCalendar | None = None,
    ) -> None:
        self.market = market
        self.calendar = calendar or XnysCalendar()
        self.policy = policy
        self._now = now or (lambda: datetime.now(timezone.utc))
        self.projection = projection or ProjectedXnysCalendar()

    # ----- validation -------------------------------------------------------------------------

    def _window(self, request: StressTestRequest) -> tuple[date, date]:
        end = request.estimation_end or self.market.today()
        start = request.estimation_start or years_before(end, self.policy.stress_default_estimation_years)
        if start > end:
            raise ValidationAppError(
                "invalid_date_range", "estimation_start must not be later than estimation_end",
                {"estimation_start": start.isoformat(), "estimation_end": end.isoformat()},
            )
        if end > self.market.today():
            raise ValidationAppError(
                "invalid_date_range", "estimation_end must not be in the future",
                {"estimation_end": end.isoformat()},
            )
        span = (end - start).days + 2 + self.policy.fx_prefetch_days
        if span > self.market.settings.max_history_days:
            raise ValidationAppError(
                "date_range_too_large", "Requested estimation window is too large",
                {"days": span, "max_days": self.market.settings.max_history_days},
            )
        return start, end

    def _limits(self, request: StressTestRequest, asset_count: int) -> StressLimits:
        p = self.policy
        max_elements = self.market.settings.stress_max_elements
        elements = request.simulations * request.horizon_sessions * (asset_count + 1)
        violations: list[dict[str, object]] = []
        if request.simulations > p.stress_max_simulations:
            violations.append({"limit": "max_simulations", "requested": request.simulations,
                               "maximum": p.stress_max_simulations})
        if request.horizon_sessions > p.stress_max_horizon_sessions:
            violations.append({"limit": "max_horizon_sessions", "requested": request.horizon_sessions,
                               "maximum": p.stress_max_horizon_sessions})
        if elements > max_elements:
            violations.append({
                "limit": "max_elements", "requested": elements, "maximum": max_elements,
                "formula": "simulations * horizon_sessions * (assets + 1)",
                "simulations": request.simulations, "horizon_sessions": request.horizon_sessions,
                "factors": asset_count + 1,
            })
        if violations:
            raise ValidationAppError(
                "stress_limit_exceeded",
                "The requested simulation exceeds the allowed computational limits; reduce the number of "
                "simulations or the horizon. Nothing was reduced automatically",
                {"violations": violations},
            )
        return StressLimits(
            max_simulations=p.stress_max_simulations, max_horizon_sessions=p.stress_max_horizon_sessions,
            min_observations=p.stress_min_observations, max_elements=max_elements, requested_elements=elements,
        )

    # ----- source data ------------------------------------------------------------------------

    def _candidate_sessions(self, start: date, end: date, warnings: list[StressWarning]) -> list[date]:
        now = self._now()
        candidates = self.calendar.sessions(start, end)
        sessions = [s for s in candidates if self.calendar.session_close(s) <= now]
        if len(sessions) < len(candidates):
            warnings.append(StressWarning(
                code="incomplete_session_excluded", severity="info",
                message="Sessions that have not closed yet are excluded from the estimation window",
                dates=candidates[len(sessions):][:_MAX_DATES],
            ))
        if len(sessions) <= self.policy.stress_min_observations:
            raise ValidationAppError(
                "insufficient_history",
                f"The estimation window contains {len(sessions)} completed NYSE sessions; at least "
                f"{self.policy.stress_min_observations + 1} are needed for "
                f"{self.policy.stress_min_observations} daily return observations",
                {"sessions": len(sessions), "minimum_observations": self.policy.stress_min_observations,
                 "estimation_start": start.isoformat(), "estimation_end": end.isoformat()},
            )
        return sessions

    def _exchange_rates(
        self, first: date, last: date, warnings: list[StressWarning], sources: list[DataSource]
    ) -> list[ExchangeRateObservation]:
        """Same retrieval as the backtest: a short prehistory, widened only into older dates."""
        fx_start = first - timedelta(days=self.policy.fx_prefetch_days)
        histories = []
        try:
            histories.append(self.market.exchange_rate_history("USD", fx_start, last))
        except NoDataError:
            pass
        rates = [row for h in histories for row in h.observations]
        if not any(row.date <= first for row in rates):
            older_start = first - timedelta(days=self.market.settings.max_history_days)
            try:
                older = self.market.exchange_rate_history("USD", older_start, fx_start - timedelta(days=1))
                histories.insert(0, older)
                rates = list(older.observations) + rates
            except NoDataError:
                pass
        if not rates:
            raise ValidationAppError(
                "missing_exchange_rate", "No official NBU rate is available for the estimation window",
                {"estimation_start": first.isoformat(), "estimation_end": last.isoformat()},
            )
        for history in histories:
            for w in history.warnings:
                warnings.append(StressWarning(
                    code="source_data_warning", severity="warning", symbol=FX_FACTOR,
                    message=f"{w.code}: {w.message}", dates=list(w.dates[:_MAX_DATES]),
                ))
            sources.append(DataSource(
                kind="exchange_rate", symbol=FX_FACTOR, provider=history.source, price_basis="official_rate",
                alignment=FX_ALIGNMENT, requested_range=history.requested_range, actual_range=history.actual_range,
                observation_count=history.observation_count, retrieved_at=history.retrieved_at,
                cache_hit=history.cache.hit,
            ))
        return sorted(rates, key=lambda o: o.date)

    # ----- run --------------------------------------------------------------------------------

    def run(self, request: StressTestRequest) -> StressTestResponse:
        p = self.policy
        start, end = self._window(request)
        allocations = validate_configuration(
            BacktestRequest(
                initial_capital_uah=request.initial_capital_uah, start_date=start, end_date=end,
                allocations=request.allocations,
            ),
            p,
        )
        symbols = [s for s, _ in allocations]
        weights = np.array([w for _, w in allocations], dtype=np.float64)
        limits = self._limits(request, len(symbols))

        warnings: list[StressWarning] = [StressWarning(
            code="publication_time_unknown", severity="info", symbol=FX_FACTOR,
            message="NBU supplies the rate's effective date (exchangedate), not an independently verified "
                    "historical publication timestamp. Rates are selected by date, never from a later date.",
        )]
        if request.simulations < p.stress_noisy_tail_below_simulations:
            warnings.append(StressWarning(
                code="few_simulations", severity="warning",
                message=f"Fewer than {p.stress_noisy_tail_below_simulations} simulations: VaR, CVaR and "
                        "the outer percentiles are noisy estimates",
            ))
        candidates = self._candidate_sessions(start, end, warnings)
        first, last = candidates[0], candidates[-1]

        # One provider/cache request per asset and one for the exchange rate.
        series: list[AssetSeries] = []
        sources: list[DataSource] = []
        price_provider = ""
        for symbol in symbols:
            asset = find_asset(symbol, ASSET_CATALOG)
            assert asset is not None  # validated above
            continuous = asset.asset_class == "crypto"
            lo, hi = source_date(first, continuous), source_date(last, continuous)
            try:
                history = self.market.price_history(symbol, lo, hi)
            except NoDataError as exc:
                raise ValidationAppError(
                    "missing_market_data",
                    "No price observations are available for an asset in the estimation window",
                    {"missing": [{"symbol": symbol, "start_date": lo.isoformat(), "end_date": hi.isoformat()}]},
                ) from exc
            price_provider = history.provider
            series.append(AssetSeries(symbol, continuous, list(history.observations)))
            for w in history.warnings:
                warnings.append(StressWarning(
                    code="source_data_warning", severity="warning", symbol=symbol,
                    message=f"{w.code}: {w.message}", dates=list(w.dates[:_MAX_DATES]),
                ))
            sources.append(DataSource(
                kind="prices", symbol=symbol, provider=history.provider,
                price_basis="close",  # replaced below once the basis is known
                alignment=CRYPTO_ALIGNMENT if continuous else US_ALIGNMENT,
                requested_range=history.requested_range, actual_range=history.actual_range,
                observation_count=history.observation_count, retrieved_at=history.retrieved_at,
                cache_hit=history.cache.hit,
            ))
        fx_sources: list[DataSource] = []
        rates = self._exchange_rates(first, last, warnings, fx_sources)

        # Coverage of every factor on the candidate sessions; nothing is filled.
        available: dict[str, np.ndarray] = {}
        for item in series:
            dates = {o.date for o in item.observations}
            available[item.symbol] = np.array(
                [source_date(s, item.is_continuous) in dates for s in candidates], dtype=bool
            )
        rate_dates = [o.date for o in rates]
        rate_index = [bisect_right(rate_dates, s) - 1 for s in candidates]  # latest rate dated <= session
        available[FX_FACTOR] = np.array([i >= 0 for i in rate_index], dtype=bool)
        carried = sum(1 for s, i in zip(candidates, rate_index) if i >= 0 and rate_dates[i] != s)

        common_mask = np.logical_and.reduce(list(available.values()))
        common_index = np.flatnonzero(common_mask)
        common = [candidates[i] for i in common_index]
        consecutive = np.diff(common_index) == 1  # both sessions of a return are neighbours
        observations = int(consecutive.sum())

        def coverage_of(name: str) -> dict[str, object]:
            mask = available[name]
            missing = [candidates[i] for i in np.flatnonzero(~mask)]
            have = np.flatnonzero(mask)
            return {
                "sessions_expected": len(candidates), "sessions_available": int(mask.sum()),
                "missing_count": len(missing), "missing_dates": missing[:_MAX_DATES],
                "coverage_ratio": float(mask.mean()),
                "first_available_session": candidates[have[0]] if have.size else None,
                "last_available_session": candidates[have[-1]] if have.size else None,
            }

        if observations < p.stress_min_observations:
            raise ValidationAppError(
                "insufficient_history",
                f"Only {observations} complete daily return observations are common to all factors; at least "
                f"{p.stress_min_observations} are required. Missing observations were not filled",
                {
                    "observations": observations, "minimum_observations": p.stress_min_observations,
                    "candidate_sessions": len(candidates), "common_sessions": len(common),
                    "coverage": [
                        {"factor": name, "sessions_available": int(mask.sum()),
                         "missing_count": int((~mask).sum()),
                         "missing_dates": [candidates[i].isoformat() for i in np.flatnonzero(~mask)[:_MAX_DATES]]}
                        for name, mask in available.items()
                    ],
                },
            )

        excluded = [candidates[i] for i in np.flatnonzero(~common_mask)]
        if excluded:
            warnings.append(StressWarning(
                code="sessions_excluded", severity="warning",
                message=f"{len(excluded)} session(s) of the requested window lack an observation for at least "
                        "one factor. They are excluded for every factor and no return is calculated across "
                        "the gap; nothing was filled",
                dates=excluded[:_MAX_DATES],
            ))

        # Existing alignment rules on the sessions that every factor covers.
        aligned = align(common, series, rates, p.fx_stale_after_days)
        for w in aligned.warnings:
            warnings.append(StressWarning(
                code=w.code, severity=w.severity, message=w.message, symbol=w.symbol, dates=list(w.dates),
            ))
        sources = [s.model_copy(update={"price_basis": aligned.price_basis[s.symbol]}) for s in sources]
        sources.extend(fx_sources)

        factors = [*symbols, FX_FACTOR]
        levels = np.column_stack([aligned.prices, aligned.fx_rates])
        try:
            returns = log_returns(levels, consecutive)
            stats = estimate_statistics(returns, p.stress_min_observations, factors)
            cholesky, correction = cholesky_factor(stats.covariance, p.stress_eigenvalue_floor_factor)
        except StressModelError as exc:
            raise ValidationAppError(exc.code, exc.message, exc.details) from exc
        if correction is not None:
            warnings.append(StressWarning(
                code="covariance_corrected", severity="warning",
                message="The covariance matrix was not positive definite. Eigenvalues below the floor were "
                        "raised to it and the matrix was rescaled to keep the original variances",
                details={
                    "min_eigenvalue_original": correction.min_eigenvalue_original,
                    "min_eigenvalue_corrected": correction.min_eigenvalue_corrected,
                    "correction_norm": correction.correction_norm,
                },
            ))

        # Starting point: the last valid session of the estimation window.
        t0 = common[-1]
        x0 = float(aligned.fx_rates[-1])
        capital_usd = convert_uah_to_usd(request.initial_capital_uah, x0)
        future = self.projection.next_sessions(t0, request.horizon_sessions)
        path_dates = [t0, *future]
        rebalance = rebalance_mask(self.projection, path_dates)

        seed = request.seed if request.seed is not None else secrets.randbelow(2_147_483_648)
        try:
            sim = simulate_portfolio(
                mean=stats.mean, cholesky=cholesky, initial_prices=aligned.prices[-1], initial_fx=x0,
                weights=weights, initial_capital_usd=capital_usd, rebalance=rebalance,
                simulations=request.simulations, horizon=request.horizon_sessions, seed=seed,
                block_elements=p.stress_block_elements,
            )
            final_usd = sim.values_usd[:, -1]
            final_fx = sim.fx_rates[:, -1]
            final_uah = final_usd * final_fx  # the exchange rate is applied exactly once
            loss_usd = losses(capital_usd, final_usd)
            loss_uah = losses(request.initial_capital_uah, final_uah)
            risk_usd = tail_risk(loss_usd, capital_usd, request.confidence)
            risk_uah = tail_risk(loss_uah, request.initial_capital_uah, request.confidence)
            attribution = currency_attribution(request.initial_capital_uah, capital_usd, final_usd, x0, final_fx)
            paths_usd, paths_uah = percentile_paths(sim, p.stress_path_percentiles, p.stress_block_elements)
        except StressModelError as exc:
            raise ValidationAppError(exc.code, exc.message, exc.details) from exc
        except ArithmeticError as exc:
            raise ValidationAppError("numerical_instability", str(exc)) from exc
        for currency, risk in (("USD", risk_usd), ("UAH", risk_uah)):
            if risk.tail_count < p.stress_min_tail_observations:
                warnings.append(StressWarning(
                    code="small_tail_sample", severity="warning", symbol=currency,
                    message=f"{currency} CVaR is the mean of only {risk.tail_count} simulation(s) with a loss "
                            "at or above VaR; increase the number of simulations or lower the confidence level",
                    details={"tail_count": float(risk.tail_count),
                             "minimum_tail_observations": float(p.stress_min_tail_observations)},
                ))

        def distribution(currency: str, d: Distribution) -> dict[str, object]:
            return {
                "currency": currency, "count": d.count, "mean": d.mean, "std": d.std,
                "minimum": d.minimum, "maximum": d.maximum,
                "percentiles": [PercentileValue(percentile=q, value=v) for q, v in d.percentiles],
                "histogram": Histogram(bin_edges=[float(e) for e in d.bin_edges],
                                       counts=[int(c) for c in d.bin_counts]),
            }

        def values_out(currency: str, values: np.ndarray) -> DistributionOut:
            return DistributionOut(**distribution(
                currency, summarize(values, p.stress_distribution_percentiles, p.stress_histogram_bins)))

        def loss_out(currency: str, values: np.ndarray) -> LossDistributionOut:
            return LossDistributionOut(
                **distribution(currency, summarize(values, p.stress_distribution_percentiles, p.stress_histogram_bins)),
                probability_of_loss=float((values > 0).mean()),
            )

        def risk_out(currency: str, r: TailRisk) -> TailRiskOut:
            return TailRiskOut(
                currency=currency, confidence=r.confidence, initial_value=r.initial_value, var=r.var,
                cvar=r.cvar, var_return=r.var_return, cvar_return=r.cvar_return, tail_count=r.tail_count,
            )

        def attribution_out(scope: str, a: Attribution, mask: np.ndarray | None) -> AttributionOut:
            pick = (lambda x: x) if mask is None else (lambda x: x[mask])
            price, fx, inter = (float(pick(x).mean()) for x in (a.price, a.fx, a.interaction))
            return AttributionOut(
                scope=scope, simulation_count=int(pick(a.price).size),
                price_contribution_uah=price, fx_contribution_uah=fx, interaction_contribution_uah=inter,
                total_pnl_uah=price + fx + inter,
                mean_asset_return=float(pick(a.asset_return).mean()),
                mean_fx_return=float(pick(a.fx_return).mean()),
            )

        coverage_factors = [
            FactorCoverage(
                factor=item.symbol, kind="asset_price", price_basis=aligned.price_basis[item.symbol],
                alignment=CRYPTO_ALIGNMENT if item.is_continuous else US_ALIGNMENT, **coverage_of(item.symbol),
            )
            for item in series
        ]
        coverage_factors.append(FactorCoverage(
            factor=FX_FACTOR, kind="exchange_rate", price_basis="official_rate", alignment=FX_ALIGNMENT,
            carried_forward_sessions=carried, **coverage_of(FX_FACTOR),
        ))

        return StressTestResponse(
            metadata=StressMetadata(
                stress_test_id=uuid.uuid4().hex,
                model_version=p.stress_model_version,
                calculated_at=self._now(),
                seed=seed,
                seed_generated=request.seed is None,
                simulations=request.simulations,
                horizon_sessions=request.horizon_sessions,
                confidence=request.confidence,
                requested_estimation_range=DateRange(start_date=start, end_date=end),
                estimation_range=DateRange(start_date=common[0], end_date=t0),
                observation_count=stats.observations,
                starting_session=t0,
                horizon_end_session=future[-1],
                initial_capital_uah=request.initial_capital_uah,
                initial_capital_usd=capital_usd,
                initial_exchange_rate=InitialExchangeRate(
                    rate=x0, rate_date=aligned.fx_rate_dates[-1], valuation_date=t0
                ),
                allocations=[AllocationOut(symbol=s, weight=float(w)) for s, w in zip(symbols, weights)],
                rebalancing=RebalancingPolicy(commission_rate=float(p.transaction_commission_rate)),
                rebalancing_count=int(rebalance.sum()),
                price_provider=price_provider,
                exchange_rate_provider="nbu",
                limits=limits,
            ),
            coverage=StressCoverage(
                candidate_sessions=len(candidates), common_sessions=len(common),
                excluded_sessions=len(excluded), excluded_dates=excluded[:_MAX_DATES],
                return_observations=stats.observations, factors=coverage_factors,
            ),
            model=FactorModel(
                factors=factors,
                mean_daily_log_return=[float(x) for x in stats.mean],
                daily_volatility=[float(x) for x in stats.volatility],
                correlation=[[float(x) for x in row] for row in stats.correlation],
                covariance_correction=(
                    CovarianceCorrectionOut(**correction.__dict__) if correction is not None else None
                ),
            ),
            results=StressResults(
                percentile_paths=PercentilePaths(
                    dates=path_dates,
                    series=[
                        PercentileSeries(percentile=float(q), usd=paths_usd[i].tolist(), uah=paths_uah[i].tolist())
                        for i, q in enumerate(p.stress_path_percentiles)
                    ],
                ),
                final_value_usd=values_out("USD", final_usd),
                final_value_uah=values_out("UAH", final_uah),
                loss_usd=loss_out("USD", loss_usd),
                loss_uah=loss_out("UAH", loss_uah),
                tail_risk_usd=risk_out("USD", risk_usd),
                tail_risk_uah=risk_out("UAH", risk_uah),
                attribution_average=attribution_out("all_simulations", attribution, None),
                attribution_tail=attribution_out("uah_tail", attribution, risk_uah.tail),
            ),
            warnings=warnings,
            data_sources=sources,
            methodology=StressMethodology(
                summary="Correlated multivariate-normal Monte Carlo of daily log returns of the portfolio assets "
                        "(USD) and of USD/UAH, estimated on common NYSE sessions; target-weight portfolio "
                        "rebalanced monthly at the close of the first NYSE session, no fees, no taxes.",
                limitations=[MethodologyNote(code=c, message=m) for c, m in LIMITATIONS],
            ),
        )
