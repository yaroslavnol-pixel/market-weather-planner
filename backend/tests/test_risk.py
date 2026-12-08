"""Risk & drawdown analytics on hand-made value series; expected values computed by hand."""

from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np
import pytest

from app.domain.risk import analyze, max_drawdown

D = tuple(date(2024, 1, 1) + timedelta(days=i) for i in range(6))


def test_max_drawdown_peak_trough_and_recovery():
    v = np.array([100, 120, 90, 60, 100, 130], dtype=float)
    dd = max_drawdown(D, v)
    assert dd.max_drawdown == pytest.approx(-0.5)  # 120 -> 60
    assert (dd.peak_date, dd.trough_date, dd.recovery_date) == (D[1], D[3], D[5])
    assert dd.recovered is True
    assert dd.peak_to_trough_sessions == 2 and dd.trough_to_recovery_sessions == 2
    assert dd.trough_to_recovery_days == 2 and dd.peak_to_recovery_days == 4


def test_unrecovered_drawdown_is_reported_as_not_recovered():
    v = np.array([100, 120, 90, 60, 100, 110], dtype=float)
    dd = max_drawdown(D, v)
    assert dd.recovered is False and dd.recovery_date is None and dd.trough_to_recovery_days is None


def test_recovery_at_exactly_the_peak_counts():
    v = np.array([100, 80, 100], dtype=float)
    assert max_drawdown(D[:3], v).recovery_date == D[2]


def test_monotonic_series_has_no_drawdown():
    dd = max_drawdown(D, np.arange(1, 7, dtype=float))
    assert dd.max_drawdown == 0.0 and dd.recovered is None and dd.peak_date is None


def test_ratios_match_hand_calculation():
    v = np.array([100, 110, 99, 108.9], dtype=float)  # returns +10%, -10%, +10%
    r = np.array([0.1, -0.1, 0.1])
    res = analyze(D[:4], v, annualization_factor=252, risk_free_rate=0.0252,
                  minimum_acceptable_return=0.0, min_periods=2)
    std = float(np.std(r, ddof=1))
    assert res.volatility == pytest.approx(std * math.sqrt(252))
    assert res.sharpe_ratio == pytest.approx((r.mean() - 0.0001) * 252 / (std * math.sqrt(252)))
    dd_dev = math.sqrt(0.01 / 3) * math.sqrt(252)  # only -10% counts, averaged over all 3
    assert res.downside_deviation == pytest.approx(dd_dev)
    assert res.sortino_ratio == pytest.approx(r.mean() * 252 / dd_dev)
    _, series = res.running_peak, res.drawdowns
    assert series.tolist() == pytest.approx([0, 0, -0.1, -0.01])


def test_insufficient_observations_give_null_with_reason():
    res = analyze(D[:3], np.array([100, 101, 102.0]), annualization_factor=252,
                  risk_free_rate=0, minimum_acceptable_return=0, min_periods=20)
    assert res.volatility is None and res.sharpe_ratio is None and res.sortino_ratio is None
    assert "volatility" in res.unavailable_reasons


def test_no_downside_gives_null_sortino():
    res = analyze(D, np.arange(1, 7, dtype=float), annualization_factor=252,
                  risk_free_rate=0, minimum_acceptable_return=0, min_periods=2)
    assert res.sortino_ratio is None and "sortino_ratio" in res.unavailable_reasons


@pytest.mark.parametrize("bad", [[100, float("nan")], [100, 0], [100]])
def test_invalid_series_rejected(bad):
    with pytest.raises(ValueError):
        analyze(D[: len(bad)], np.array(bad, dtype=float), annualization_factor=252,
                risk_free_rate=0, minimum_acceptable_return=0, min_periods=1)
