"""VaR / CVaR, distribution summaries and USD/UAH attribution on known synthetic outcomes."""

from __future__ import annotations

from statistics import NormalDist

import numpy as np
import pytest

from app.domain.monte_carlo import simulate_portfolio
from app.domain.tail_risk import currency_attribution, losses, summarize, tail_risk


def test_var_and_cvar_on_a_known_discrete_distribution():
    """Losses 1..100: Q_0.95 by linear interpolation = 95.05; tail = 96..100, mean 98."""
    loss = np.arange(1.0, 101.0)
    r = tail_risk(loss, 1_000.0, 0.95)
    assert r.var == pytest.approx(95.05) and r.cvar == pytest.approx(98.0)
    assert r.tail_count == 5 and r.simulations == 100
    assert r.var_return == pytest.approx(0.09505) and r.cvar_return == pytest.approx(0.098)
    assert loss[r.tail].tolist() == [96.0, 97.0, 98.0, 99.0, 100.0]


def test_var_is_a_loss_quantile_not_a_return_quantile():
    """VaR_c = initial - Q_{1-c}(final); gains are negative losses and are never clamped."""
    final = np.random.default_rng(2).normal(1_050.0, 100.0, size=5_000)
    loss = losses(1_000.0, final)
    r = tail_risk(loss, 1_000.0, 0.95)
    assert r.var == pytest.approx(1_000.0 - np.quantile(final, 0.05), abs=1e-9)
    assert r.var > 0 and r.cvar > r.var
    gains_only = tail_risk(losses(1_000.0, np.array([1_100.0, 1_200.0, 1_300.0])), 1_000.0, 0.95)
    assert gains_only.var < 0 and gains_only.cvar < 0  # reported as gains, not clamped to zero


def test_var_and_cvar_match_the_normal_distribution():
    sigma = 250.0
    loss = np.random.default_rng(4).normal(0.0, sigma, size=400_000)
    for c in (0.90, 0.95, 0.99):
        r = tail_risk(loss, 10_000.0, c)
        z = NormalDist().inv_cdf(c)
        assert r.var == pytest.approx(sigma * z, rel=0.02)
        assert r.cvar == pytest.approx(sigma * NormalDist().pdf(z) / (1 - c), rel=0.02)


def test_confidence_levels_are_mathematically_consistent():
    loss = np.random.default_rng(6).standard_t(4, size=20_000) * 100.0
    previous = None
    for c in (0.5, 0.8, 0.9, 0.95, 0.99, 0.999):
        r = tail_risk(loss, 5_000.0, c)
        assert r.cvar >= r.var
        assert r.tail_count == int((loss >= r.var).sum())
        assert r.tail_count / r.simulations == pytest.approx(1 - c, abs=1.0 / 20_000 + 1e-12)
        if previous is not None:
            assert r.var >= previous.var and r.cvar >= previous.cvar and r.tail_count <= previous.tail_count
        previous = r


def test_identical_losses_give_equal_var_and_cvar():
    r = tail_risk(np.full(50, 12.5), 100.0, 0.95)
    assert r.var == r.cvar == 12.5 and r.tail_count == 50


def test_invalid_inputs_are_rejected():
    for bad in (dict(loss=np.array([]), c=0.95), dict(loss=np.array([1.0, np.nan]), c=0.95),
                dict(loss=np.array([1.0, 2.0]), c=1.0), dict(loss=np.array([1.0, 2.0]), c=0.0)):
        with pytest.raises(ValueError):
            tail_risk(bad["loss"], 100.0, bad["c"])
    with pytest.raises(ValueError):
        tail_risk(np.array([1.0]), 0.0, 0.95)


def test_usd_and_uah_tail_risk_are_calculated_independently():
    """USD and UAH losses with different orderings give different tails, each correct on its own."""
    final_usd = np.array([900.0, 950.0, 1_000.0, 1_050.0, 1_100.0])
    final_fx = np.array([44.0, 36.0, 40.0, 40.0, 30.0])  # initial rate 40
    usd = tail_risk(losses(1_000.0, final_usd), 1_000.0, 0.75)
    uah = tail_risk(losses(40_000.0, final_usd * final_fx), 40_000.0, 0.75)
    assert usd.var == pytest.approx(50.0) and usd.cvar == pytest.approx(75.0)
    # UAH finals: 39600, 34200, 40000, 42000, 33000 -> losses 400, 5800, 0, -2000, 7000
    assert uah.var == pytest.approx(5_800.0) and uah.cvar == pytest.approx(6_400.0)
    assert usd.tail.tolist() == [True, True, False, False, False]
    assert uah.tail.tolist() == [False, True, False, False, True]


def test_distribution_summary():
    values = np.arange(1.0, 101.0)
    d = summarize(values, (5.0, 50.0, 95.0), bins=10)
    assert (d.count, d.mean, d.minimum, d.maximum) == (100, 50.5, 1.0, 100.0)
    assert d.std == pytest.approx(values.std(ddof=1))
    assert dict(d.percentiles) == pytest.approx({5.0: 5.95, 50.0: 50.5, 95.0: 95.05})
    assert d.bin_counts.tolist() == [10] * 10 and len(d.bin_edges) == 11


# ----- currency attribution ------------------------------------------------------------------

def test_attribution_hand_values():
    """C = 80 000 UAH at 40 -> 2 000 USD. Assets -10%, rate +20%: UAH return = 0.9 * 1.2 - 1 = +8%."""
    a = currency_attribution(80_000.0, 2_000.0, np.array([1_800.0]), 40.0, np.array([48.0]))
    assert a.price[0] == pytest.approx(-8_000.0) and a.fx[0] == pytest.approx(16_000.0)
    assert a.interaction[0] == pytest.approx(-1_600.0)
    assert a.total[0] == pytest.approx(6_400.0) == pytest.approx(1_800.0 * 48.0 - 80_000.0)


def _simulated(capital_uah=1_000_000.0, x0=41.5, chol=None, mean=None, simulations=4_000):
    vol = np.array([0.012, 0.04, 0.006])
    corr = np.array([[1.0, 0.3, -0.25], [0.3, 1.0, 0.05], [-0.25, 0.05, 1.0]])
    sim = simulate_portfolio(
        mean=np.array([0.0003, 0.0008, 0.0002]) if mean is None else mean,
        cholesky=np.linalg.cholesky(corr * np.outer(vol, vol)) if chol is None else chol,
        initial_prices=np.array([500.0, 65_000.0]), initial_fx=x0, weights=np.array([0.7, 0.3]),
        initial_capital_usd=capital_uah / x0, rebalance=np.zeros(127, dtype=bool),
        simulations=simulations, horizon=126, seed=99,
    )
    return sim, capital_uah / x0


def test_contributions_sum_to_total_uah_pnl_for_every_simulation():
    capital = 1_000_000.0
    sim, capital_usd = _simulated(capital)
    final_usd, final_fx = sim.values_usd[:, -1], sim.fx_rates[:, -1]
    a = currency_attribution(capital, capital_usd, final_usd, 41.5, final_fx)
    pnl = final_usd * final_fx - capital  # the exchange rate applied exactly once
    assert np.abs(a.total - pnl).max() <= 1e-9
    assert np.abs(a.pnl_uah - pnl).max() <= 1e-9
    # Converting assets to UAH and applying the rate again would give a different number.
    assert np.abs(final_usd * final_fx * final_fx / 41.5 - capital - pnl).max() > 1.0


def test_tail_attribution_reconciles_with_uah_cvar():
    capital = 1_000_000.0
    sim, capital_usd = _simulated(capital)
    final_usd, final_fx = sim.values_usd[:, -1], sim.fx_rates[:, -1]
    risk = tail_risk(losses(capital, final_usd * final_fx), capital, 0.95)
    a = currency_attribution(capital, capital_usd, final_usd, 41.5, final_fx)
    tail_total = a.price[risk.tail].mean() + a.fx[risk.tail].mean() + a.interaction[risk.tail].mean()
    assert tail_total == pytest.approx(-risk.cvar, abs=1e-8)
    assert risk.tail_count == pytest.approx(0.05 * 4_000, abs=1)


def test_zero_fx_volatility_gives_identical_relative_usd_and_uah_losses():
    vol = np.array([0.012, 0.04])
    corr = np.array([[1.0, 0.3], [0.3, 1.0]])
    chol = np.zeros((3, 3))
    chol[:2, :2] = np.linalg.cholesky(corr * np.outer(vol, vol))  # the rate has no variance and no drift
    capital = 500_000.0
    sim, capital_usd = _simulated(capital, chol=chol, mean=np.array([0.0003, 0.0008, 0.0]), simulations=2_000)
    assert (sim.fx_rates == 41.5).all()
    final_usd = sim.values_usd[:, -1]
    usd = tail_risk(losses(capital_usd, final_usd), capital_usd, 0.95)
    uah = tail_risk(losses(capital, final_usd * sim.fx_rates[:, -1]), capital, 0.95)
    assert uah.var_return == pytest.approx(usd.var_return, abs=1e-12)
    assert uah.cvar_return == pytest.approx(usd.cvar_return, abs=1e-12)
    assert np.array_equal(usd.tail, uah.tail)
    a = currency_attribution(capital, capital_usd, final_usd, 41.5, sim.fx_rates[:, -1])
    assert (a.fx == 0).all() and (a.interaction == 0).all()


# ----- audit: interpolated VaR versus the observations averaged in CVaR -----------------------

@pytest.mark.parametrize("simulations, confidence, tail_count", [
    (100, 0.95, 5),      # VaR lies between the 95th and 96th ordered loss -> 5 observations above it
    (101, 0.95, 6),      # VaR is exactly the 96th ordered loss -> it is included (ties count)
    (1_000, 0.95, 50),
    (1_000, 0.999, 1),   # CVaR is the single largest loss
    (10, 0.99, 1),
    (2, 0.95, 1),
    (1, 0.95, 1),        # one simulation: VaR = CVaR = that loss
])
def test_tail_is_every_observation_at_or_above_the_interpolated_var(simulations, confidence, tail_count):
    loss = np.random.default_rng(simulations).normal(0.0, 100.0, simulations)
    r = tail_risk(loss, 1_000.0, confidence)
    ordered = np.sort(loss)
    assert r.tail_count == tail_count == int((loss >= r.var).sum())
    assert r.var <= ordered[-1]  # interpolation never passes the largest loss: the tail is never empty
    if tail_count < simulations:
        assert ordered[simulations - tail_count - 1] <= r.var <= ordered[simulations - tail_count]
    assert r.cvar == pytest.approx(ordered[simulations - tail_count:].mean(), rel=1e-12)
    assert r.cvar >= r.var
    # The tail never holds more than (1 - confidence) of the simulations, plus the VaR observation itself.
    assert tail_count <= (1 - confidence) * (simulations - 1) + 1 + 1e-9


def test_tail_risk_is_scale_invariant():
    base = np.random.default_rng(1).normal(0.0, 1.0, 5_000)
    reference = tail_risk(base, 10.0, 0.95)
    for scale in (1e-6, 1e6, 1e12):
        r = tail_risk(base * scale, 10.0 * scale, 0.95)
        assert r.tail_count == reference.tail_count == 250 and np.array_equal(r.tail, reference.tail)
        assert r.var_return == pytest.approx(reference.var_return, rel=1e-9)
        assert r.cvar_return == pytest.approx(reference.cvar_return, rel=1e-9)
