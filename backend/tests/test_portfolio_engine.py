"""Engine tests with hand-computed expected values. Synthetic data only.

Reference case (2 assets, 50/50, 80 000 UAH, rate 40 -> 2 000 USD):
  t0: A=100, B=50  -> holdings A=10, B=20
  t1: A=110, B=50  -> V = 1100 + 1000 = 2100 (+5%); weights 11/21, 10/21
  t2: A=121, B=45  -> no rebalance: 1210 + 900 = 2110
                      rebalance at t1 close (A=1050/110, B=21): 1155 + 945 = 2100
"""

from datetime import date

import numpy as np
import pytest

from app.domain.portfolio_engine import annualized_return, convert_uah_to_usd, run_backtest

D = [date(2024, 1, 30), date(2024, 1, 31), date(2024, 2, 1)]
PRICES = np.array([[100.0, 50.0], [110.0, 50.0], [121.0, 45.0]])
FX = np.array([40.0, 41.0, 42.0])
W = np.array([0.5, 0.5])


def run(rebalance=frozenset(), prices=PRICES, fx=FX, w=W, capital=80_000.0, dates=D):
    return run_backtest(dates, ["A", "B"], prices, fx, w, capital, rebalance)


def test_uah_to_usd_conversion_divides_by_uah_per_usd():
    assert convert_uah_to_usd(100_000, 40.0) == 2_500.0
    assert convert_uah_to_usd(38_014.4, 38.0144) == pytest.approx(1_000.0)
    for bad in ((0, 40), (-1, 40), (100, 0), (100, float("nan"))):
        with pytest.raises(ValueError):
            convert_uah_to_usd(*bad)


def test_initial_allocation_follows_target_weights():
    r = run(w=np.array([0.25, 0.75]))
    assert r.initial_capital_usd == 2_000.0
    assert r.initial_values_usd.tolist() == [500.0, 1500.0]
    assert r.values_usd[0] == 2_000.0 and r.values_uah[0] == pytest.approx(80_000.0)
    assert r.cumulative_returns_usd[0] == 0.0 and np.isnan(r.daily_returns_usd[0])


def test_daily_values_and_returns_without_rebalancing():
    r = run()
    assert r.values_usd.tolist() == pytest.approx([2000.0, 2100.0, 2110.0])
    assert r.daily_returns_usd[1:].tolist() == pytest.approx([0.05, 2110 / 2100 - 1])
    assert r.cumulative_returns_usd.tolist() == pytest.approx([0.0, 0.05, 0.055])
    assert r.rebalances == ()


def test_weights_drift_between_rebalances():
    """A fixed 50/50 average of asset returns would give t2 = 2100 * (1 + 0.5*0.1 - 0.5*0.1) = 2100."""
    r = run()
    assert r.values_usd[2] == pytest.approx(2110.0)  # holdings-based: A's weight had drifted above 50%
    assert r.ending_weights_before_rebalance.tolist() == pytest.approx([1210 / 2110, 900 / 2110])


def test_rebalancing_preserves_value_and_affects_only_later_sessions():
    r = run(rebalance={D[1]})
    assert r.values_usd[1] == pytest.approx(2100.0)  # same as without rebalancing: no look-ahead
    assert r.values_usd[2] == pytest.approx(2100.0)  # 1050/110*121 + 21*45
    (e,) = r.rebalances
    assert e.date == D[1]
    assert e.value_usd_before == pytest.approx(2100.0) and e.value_usd_after == pytest.approx(2100.0)
    assert e.previous_weights == pytest.approx((1100 / 2100, 1000 / 2100))
    assert e.target_weights == (0.5, 0.5)


def test_initial_date_is_never_a_rebalancing_event_and_no_commission():
    r = run(rebalance={D[0], D[1]})
    assert [e.date for e in r.rebalances] == [D[1]]
    assert all(e.value_usd_after == pytest.approx(e.value_usd_before) for e in r.rebalances)


def test_uah_valuation_uses_each_dates_rate():
    r = run()
    assert r.values_uah.tolist() == pytest.approx([80_000.0, 2100 * 41, 2110 * 42])
    assert r.daily_returns_uah[1] == pytest.approx(1.05 * 41 / 40 - 1)
    assert r.cumulative_returns_uah[2] == pytest.approx(2110 * 42 / 80_000 - 1)
    # Currency effect stays separable: (1 + r_uah) = (1 + r_usd) * F_T / F_0.
    assert 1 + r.cumulative_returns_uah[2] == pytest.approx((1 + r.cumulative_returns_usd[2]) * 42 / 40)


def test_contributions_sum_to_total_profit():
    r = run(rebalance={D[1]})
    assert r.pnl_usd.tolist() == pytest.approx([100 + 1050 / 110 * 11, -105.0])  # [205, -105]
    assert r.pnl_usd.sum() == pytest.approx(r.values_usd[-1] - r.values_usd[0])
    assert r.ending_values_usd.sum() == pytest.approx(r.values_usd[-1])


def test_flat_prices_give_zero_returns_and_single_asset_tracks_price():
    flat = run(prices=np.full((3, 2), 10.0), fx=np.full(3, 40.0))
    assert flat.cumulative_returns_usd.tolist() == [0.0, 0.0, 0.0]
    one = run_backtest(D, ["A"], PRICES[:, :1], FX, np.array([1.0]), 4_000.0, {D[1]})
    assert one.values_usd.tolist() == pytest.approx([100.0, 110.0, 121.0])


def test_engine_is_deterministic():
    a, b = run(rebalance={D[1]}), run(rebalance={D[1]})
    assert a.values_uah.tolist() == b.values_uah.tolist()


@pytest.mark.parametrize("kwargs", [
    {"w": np.array([0.5, 0.4])}, {"w": np.array([0.6, 0.6])}, {"w": np.array([1.5, -0.5])},
    {"capital": 0.0}, {"capital": -5.0},
    {"prices": np.array([[100.0, 50.0], [np.nan, 50.0], [121.0, 45.0]])},
    {"prices": np.array([[100.0, 50.0], [0.0, 50.0], [121.0, 45.0]])},
    {"fx": np.array([40.0, 0.0, 42.0])},
    {"dates": [D[0], D[0], D[2]]},
])
def test_engine_rejects_invalid_inputs_instead_of_repairing_them(kwargs):
    with pytest.raises(ValueError):
        run(**kwargs)


def test_annualized_return():
    assert annualized_return(100.0, 121.0, 730, 365.0) == pytest.approx(0.10)
    with pytest.raises(ValueError):
        annualized_return(100.0, 121.0, 0, 365.25)
