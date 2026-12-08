"""Monte Carlo engine: statistics, covariance repair, reproducibility and valuation. Synthetic data only."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from app.domain.calendar import XnysCalendar, first_sessions_of_months
from app.domain.monte_carlo import (
    StressModelError,
    cholesky_factor,
    correlated_log_returns,
    estimate_statistics,
    log_returns,
    percentile_paths,
    simulate_portfolio,
    value_paths,
)
from app.domain.portfolio_engine import convert_uah_to_usd, run_backtest
from app.domain.session_projection import ProjectedXnysCalendar
from app.services.stress_test import rebalance_mask

MEAN = np.array([0.0004, 0.0010, 0.0002])
VOL = np.array([0.010, 0.035, 0.004])
CORR = np.array([[1.0, 0.35, -0.20], [0.35, 1.0, 0.10], [-0.20, 0.10, 1.0]])
COV = CORR * np.outer(VOL, VOL)
CHOL = np.linalg.cholesky(COV)


def simulate(seed=7, simulations=300, horizon=60, block_elements=1_000_000, mean=MEAN, chol=CHOL, rebalance=None):
    mask = np.zeros(horizon + 1, dtype=bool) if rebalance is None else rebalance
    return simulate_portfolio(
        mean=mean, cholesky=chol, initial_prices=np.array([450.0, 60_000.0]), initial_fx=41.5,
        weights=np.array([0.6, 0.4]), initial_capital_usd=2_500.0, rebalance=mask,
        simulations=simulations, horizon=horizon, seed=seed, block_elements=block_elements,
    )


# ----- statistical estimation ---------------------------------------------------------------

def test_log_returns_and_statistics_match_hand_values():
    levels = np.array([[100.0, 40.0], [110.0, 40.0], [99.0, 42.0], [99.0, 39.9]])
    r = log_returns(levels)
    assert r[0].tolist() == [pytest.approx(np.log(1.1)), 0.0]
    stats = estimate_statistics(r, min_observations=3, factor_names=["A", "FX"])
    assert stats.observations == 3
    assert stats.mean == pytest.approx(r.mean(axis=0))
    assert stats.covariance == pytest.approx(np.cov(r.T, ddof=1))
    assert stats.volatility == pytest.approx(r.std(axis=0, ddof=1))
    assert stats.correlation[0, 1] == pytest.approx(np.corrcoef(r.T)[0, 1])
    assert np.array_equal(stats.covariance, stats.covariance.T)


def test_returns_across_a_gap_are_dropped_for_every_factor():
    levels = np.array([[100.0, 40.0], [110.0, 41.0], [121.0, 42.0], [133.1, 43.0]])
    r = log_returns(levels, consecutive=np.array([True, False, True]))
    assert r.shape == (2, 2)
    assert r[:, 0] == pytest.approx([np.log(1.1), np.log(1.1)])


def test_too_few_observations_is_an_explicit_error():
    r = np.random.default_rng(1).normal(0, 0.01, size=(100, 3))
    with pytest.raises(StressModelError) as e:
        estimate_statistics(r, min_observations=252)
    assert e.value.code == "insufficient_history"
    assert e.value.details == {"observations": 100, "minimum_observations": 252}


def test_zero_variance_factor_is_rejected_not_given_a_zero_correlation():
    r = np.random.default_rng(1).normal(0, 0.01, size=(300, 3))
    r[:, 2] = 0.0  # e.g. a pegged exchange rate
    with pytest.raises(StressModelError) as e:
        estimate_statistics(r, 252, ["SPY", "QQQ", "USD/UAH"])
    assert e.value.code == "zero_variance_factor" and e.value.details == {"factors": ["USD/UAH"]}


def test_non_finite_inputs_are_rejected():
    r = np.random.default_rng(1).normal(0, 0.01, size=(300, 2))
    r[5, 1] = np.nan
    with pytest.raises(StressModelError) as e:
        estimate_statistics(r, 252)
    assert e.value.code == "numerical_instability"
    with pytest.raises(StressModelError):
        log_returns(np.array([[1.0, 2.0], [0.0, 2.0]]))


# ----- Cholesky and covariance repair -------------------------------------------------------

def test_positive_definite_covariance_is_not_modified():
    lower, correction = cholesky_factor(COV)
    assert correction is None
    assert lower @ lower.T == pytest.approx(COV, rel=1e-12)


def test_singular_covariance_is_repaired_and_reported():
    r = np.random.default_rng(3).normal(0, 0.01, size=(400, 2))
    r = np.column_stack([r, r[:, 0] + r[:, 1], r[:, 0] - r[:, 1], 2 * r[:, 0]])  # rank 2 of 5
    cov = np.cov(r.T, ddof=1)
    cov[2, 3] = cov[3, 2] = cov[2, 3] + 1e-5  # inconsistent pair: not positive semi-definite
    with pytest.raises(np.linalg.LinAlgError):
        np.linalg.cholesky(cov)
    lower, correction = cholesky_factor(cov)
    repaired = lower @ lower.T
    assert correction is not None
    assert correction.min_eigenvalue_original < 0 < correction.min_eigenvalue_corrected
    assert correction.eigenvalue_floor == pytest.approx(correction.max_eigenvalue * np.sqrt(np.finfo(float).eps))
    assert correction.correction_norm == pytest.approx(np.linalg.norm(repaired - cov), rel=1e-6)
    assert correction.correction_norm > 0
    assert np.diag(repaired) == pytest.approx(np.diag(cov), rel=1e-12)  # marginal variances preserved


def test_uncorrectable_covariance_is_a_structured_error():
    for bad in (np.array([[1.0, 2.0], [2.0, -1.0]]), np.array([[1.0, np.nan], [np.nan, 1.0]]), -np.eye(2)):
        with pytest.raises(StressModelError) as e:
            cholesky_factor(bad)
        assert e.value.code == "invalid_covariance"


# ----- random generation --------------------------------------------------------------------

def test_simulated_moments_reproduce_the_estimated_parameters():
    draws = correlated_log_returns(np.random.default_rng(11), MEAN, CHOL, 500, 800).reshape(-1, 3)
    assert draws.std(axis=0, ddof=1) == pytest.approx(VOL, rel=0.01)
    assert np.corrcoef(draws.T) == pytest.approx(CORR, abs=0.01)
    assert draws.mean(axis=0) == pytest.approx(MEAN, abs=4 * VOL.max() / np.sqrt(draws.shape[0]))


def test_same_seed_is_identical_and_different_seeds_differ():
    a, b, c = simulate(seed=7), simulate(seed=7), simulate(seed=8)
    assert np.array_equal(a.values_usd, b.values_usd) and np.array_equal(a.fx_rates, b.fx_rates)
    assert not np.array_equal(a.values_usd, c.values_usd)
    assert not np.array_equal(a.fx_rates[:, 1:], c.fx_rates[:, 1:])


def test_result_does_not_depend_on_the_block_size():
    whole, blocks = simulate(block_elements=10**9), simulate(block_elements=60 * 3 * 7)
    assert np.array_equal(whole.values_usd, blocks.values_usd)
    assert np.array_equal(whole.fx_rates, blocks.fx_rates)


def test_outputs_are_finite_positive_and_start_at_the_initial_state():
    sim = simulate(simulations=500, horizon=252)
    assert sim.values_usd.shape == sim.fx_rates.shape == (500, 253)
    assert np.isfinite(sim.values_usd).all() and (sim.values_usd > 0).all()
    assert np.isfinite(sim.fx_rates).all() and (sim.fx_rates > 0).all()
    assert (sim.values_usd[:, 0] == 2_500.0).all() and (sim.fx_rates[:, 0] == 41.5).all()


def test_overflow_is_reported_as_numerical_instability():
    with pytest.raises(StressModelError) as e:
        simulate(mean=np.array([5.0, 5.0, 5.0]), simulations=5, horizon=200)
    assert e.value.code == "numerical_instability"


def test_deterministic_drift_applies_fx_exactly_once():
    """No randomness (L = 0): one asset grows by exp(mu_a * H), the rate by exp(mu_fx * H)."""
    horizon, mu_a, mu_fx = 10, 0.01, 0.02
    sim = simulate_portfolio(
        mean=np.array([mu_a, mu_fx]), cholesky=np.zeros((2, 2)), initial_prices=np.array([100.0]),
        initial_fx=40.0, weights=np.array([1.0]), initial_capital_usd=2_000.0,
        rebalance=np.zeros(horizon + 1, dtype=bool), simulations=3, horizon=horizon, seed=1,
    )
    assert sim.values_usd[:, -1] == pytest.approx(2_000.0 * np.exp(mu_a * horizon), rel=1e-12)
    uah = sim.values_usd[:, -1] * sim.fx_rates[:, -1]
    assert uah == pytest.approx(80_000.0 * np.exp((mu_a + mu_fx) * horizon), rel=1e-12)


def test_percentile_paths_end_at_the_final_distribution_percentiles():
    sim = simulate(simulations=400, horizon=30)
    q = (5.0, 25.0, 50.0, 75.0, 95.0)
    usd, uah = percentile_paths(sim, q, chunk_elements=400 * 7)  # several column chunks
    assert usd.shape == uah.shape == (5, 31)
    assert (usd[:, 0] == 2_500.0).all() and uah[:, 0] == pytest.approx(2_500.0 * 41.5)
    assert np.array_equal(usd[:, -1], np.percentile(sim.values_usd[:, -1], q))
    assert np.array_equal(uah[:, -1], np.percentile(sim.values_usd[:, -1] * sim.fx_rates[:, -1], q))
    assert (np.diff(usd, axis=0) >= 0).all() and (np.diff(uah, axis=0) >= 0).all()


# ----- portfolio valuation against the existing engine --------------------------------------

def _engine_case(seed: int = 5):
    cal = XnysCalendar()
    dates = cal.sessions(date(2024, 1, 17), date(2024, 5, 10))
    rng = np.random.default_rng(seed)
    n = 5
    prices = np.array([450.0, 380.0, 190.0, 95.0, 42_000.0]) * np.exp(
        np.cumsum(rng.normal(0.0003, 0.02, size=(len(dates), n)), axis=0)
    )
    fx = 38.0 * np.exp(np.cumsum(rng.normal(0.0002, 0.003, size=len(dates))))
    weights = np.array([0.35, 0.20, 0.15, 0.20, 0.10])
    rebalance_dates = {d for d in first_sessions_of_months(cal, dates[0], dates[-1]) if d != dates[0]}
    return cal, dates, prices, fx, weights, rebalance_dates


def test_vectorized_valuation_matches_the_existing_engine_within_1e_12():
    cal, dates, prices, fx, weights, rebalance_dates = _engine_case()
    capital_uah = 1_000_000.0
    engine = run_backtest(dates, list("ABCDE"), prices, fx, weights, capital_uah, rebalance_dates)
    assert len(engine.rebalances) == 4  # Feb, Mar, Apr, May

    mask = rebalance_mask(cal, dates)
    assert [d for d, m in zip(dates, mask) if m] == sorted(rebalance_dates)
    other = prices * np.linspace(1.0, 1.3, len(dates))[:, None]  # a second, different path
    values = value_paths(
        np.stack([prices, other]), weights, convert_uah_to_usd(capital_uah, float(fx[0])), mask
    )
    assert np.abs(values[0] - engine.values_usd).max() <= 1e-12
    assert np.abs(values[0] * fx - engine.values_uah).max() <= 1e-12
    engine_other = run_backtest(dates, list("ABCDE"), other, fx, weights, capital_uah, rebalance_dates)
    assert np.abs(values[1] - engine_other.values_usd).max() <= 1e-12


def test_rebalancing_changes_values_only_after_the_rebalancing_session():
    cal, dates, prices, fx, weights, rebalance_dates = _engine_case()
    mask = rebalance_mask(cal, dates)
    held = value_paths(prices[None], weights, 25_000.0, np.zeros(len(dates), dtype=bool))[0]
    rebalanced = value_paths(prices[None], weights, 25_000.0, mask)[0]
    first = int(np.flatnonzero(mask)[0])
    assert np.array_equal(held[: first + 1], rebalanced[: first + 1])  # same up to and including that close
    assert not np.isclose(held[first + 1 :], rebalanced[first + 1 :], rtol=1e-12).all()
    assert not mask[0]


def test_projected_sessions_follow_the_exchange_calendar_and_the_monthly_rule():
    projection = ProjectedXnysCalendar()
    t0 = date(2024, 6, 28)
    future = projection.next_sessions(t0, 300)
    assert future[:3] == [date(2024, 7, 1), date(2024, 7, 2), date(2024, 7, 3)]
    assert date(2024, 7, 4) not in future and date(2024, 12, 25) not in future
    assert future == XnysCalendar().sessions(date(2024, 6, 29), future[-1])  # same source as the backtest
    mask = rebalance_mask(projection, [t0, *future])
    firsts = [d for d, m in zip([t0, *future], mask) if m]
    assert firsts[:3] == [date(2024, 7, 1), date(2024, 8, 1), date(2024, 9, 3)]  # 2 Sep 2024 is Labor Day
    assert len(projection.next_sessions(date(2026, 12, 7), 2_520)) == 2_520  # beyond the backtest calendar
    assert rebalance_mask(projection, [date(2024, 7, 1), date(2024, 7, 2)]).tolist() == [False, False]


def test_simulation_with_rebalancing_matches_the_engine_on_a_simulated_path():
    """Rebuild one simulated price path and value it with the existing engine."""
    projection = ProjectedXnysCalendar()
    t0 = date(2024, 6, 28)
    horizon = 90
    dates = [t0, *projection.next_sessions(t0, horizon)]
    mask = rebalance_mask(projection, dates)
    sim = simulate(seed=21, simulations=4, horizon=horizon, rebalance=mask)
    factors = correlated_log_returns(np.random.default_rng(21), MEAN, CHOL, 4, horizon)
    level = np.exp(np.cumsum(factors, axis=1))
    for k in range(4):
        prices = np.vstack([[450.0, 60_000.0], level[k, :, :2] * np.array([450.0, 60_000.0])])
        fx = np.concatenate([[41.5], 41.5 * level[k, :, 2]])
        engine = run_backtest(
            dates, ["A", "B"], prices, fx, np.array([0.6, 0.4]), 2_500.0 * 41.5,
            {d for d, m in zip(dates, mask) if m},
        )
        assert np.abs(sim.values_usd[k] - engine.values_usd).max() <= 1e-9
        assert np.abs(sim.values_usd[k] * sim.fx_rates[k] - engine.values_uah).max() <= 1e-7


# ----- audit regressions --------------------------------------------------------------------

def test_factor_order_is_preserved_from_covariance_to_simulated_paths():
    """Each factor keeps its own volatility and correlations through the full simulator."""
    def one_session(weights):
        return simulate_portfolio(
            mean=np.zeros(3), cholesky=CHOL, initial_prices=np.array([100.0, 50.0]), initial_fx=40.0,
            weights=np.array(weights), initial_capital_usd=1_000.0, rebalance=np.zeros(2, dtype=bool),
            simulations=200_000, horizon=1, seed=3,
        )
    first, second = one_session([1.0, 0.0]), one_session([0.0, 1.0])
    r0 = np.log(first.values_usd[:, 1] / 1_000.0)  # only asset 0 held
    r1 = np.log(second.values_usd[:, 1] / 1_000.0)  # only asset 1 held
    rfx = np.log(first.fx_rates[:, 1] / 40.0)
    assert [r0.std(ddof=1), r1.std(ddof=1), rfx.std(ddof=1)] == pytest.approx(VOL.tolist(), rel=0.01)
    assert np.corrcoef([r0, r1, rfx]) == pytest.approx(CORR, abs=0.01)
    assert np.array_equal(first.fx_rates, second.fx_rates)  # same seed, same factor draws


def test_every_requested_simulation_is_produced_whatever_the_block_size():
    for simulations, block_elements in ((1, 10), (7, 1), (301, 60 * 3 * 7), (1_000, 60 * 3 * 999)):
        sim = simulate(simulations=simulations, block_elements=block_elements)
        assert sim.values_usd.shape == sim.fx_rates.shape == (simulations, 61)
        assert np.isfinite(sim.values_usd).all() and (sim.values_usd[:, -1] != sim.values_usd[:, 0]).all()
        assert len(np.unique(sim.values_usd[:, -1])) == simulations  # no block was reused or skipped


def test_projected_calendar_handles_ranges_that_start_or_end_on_a_calendar_boundary():
    """Regression: 1 January of a five-year bucket is not a session and used to raise."""
    projection = ProjectedXnysCalendar()
    backtest_calendar = XnysCalendar()
    assert projection.sessions(date(2025, 1, 1), date(2025, 1, 6)) == [
        date(2025, 1, 2), date(2025, 1, 3), date(2025, 1, 6)
    ]
    assert projection.next_sessions(date(2024, 12, 31), 2)[0] == date(2025, 1, 2)
    assert projection.sessions(date(2029, 12, 28), date(2030, 1, 2)) == [
        date(2029, 12, 28), date(2029, 12, 31), date(2030, 1, 2)
    ]
    for t0 in (date(2025, 1, 15), date(2020, 1, 2), date(2024, 12, 31), date(2019, 12, 31)):
        future = projection.next_sessions(t0, 300)
        path = [t0, *future]
        assert future == backtest_calendar.sessions(t0 + (date(2025, 1, 2) - date(2025, 1, 1)), future[-1])
        expected = {d for d in first_sessions_of_months(backtest_calendar, t0, path[-1]) if d != t0}
        assert {d for d, m in zip(path, rebalance_mask(projection, path)) if m} == expected
    assert projection.sessions(date(2025, 1, 6), date(2025, 1, 2)) == []
