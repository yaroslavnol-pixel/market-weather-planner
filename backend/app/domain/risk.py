"""Deterministic risk & drawdown analytics over an existing valuation series. Pure NumPy, no I/O.

Inputs are the backtest engine's session dates and portfolio values; nothing is re-simulated.
Periodic returns are simple session-to-session returns r_t = V_t / V_{t-1} - 1 (t >= 1).
  volatility   = std(r, ddof=1) * sqrt(A)
  sharpe       = (mean(r) - rf/A) * A / volatility                      rf = annual risk-free rate
  downside dev = sqrt(mean(min(r - mar/A, 0)^2)) * sqrt(A)              over ALL periods
  sortino      = (mean(r) - mar/A) * A / downside dev                   mar = annual MAR
  drawdown_t   = V_t / max(V_0..V_t) - 1   (<= 0)
A metric that cannot be computed honestly is None with a reason; it is never filled in.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

import numpy as np


@dataclass(frozen=True)
class MaxDrawdown:
    max_drawdown: float  # <= 0; 0 when the value never fell below a prior peak
    peak_date: date | None
    trough_date: date | None
    recovery_date: date | None
    recovered: bool | None  # None when there was no drawdown
    peak_to_trough_sessions: int | None
    trough_to_recovery_sessions: int | None
    trough_to_recovery_days: int | None
    peak_to_recovery_days: int | None


@dataclass(frozen=True)
class RiskResult:
    period_count: int
    annualization_factor: int
    volatility: float | None
    sharpe_ratio: float | None
    sortino_ratio: float | None
    downside_deviation: float | None
    unavailable_reasons: dict[str, str]
    drawdown: MaxDrawdown
    running_peak: np.ndarray
    drawdowns: np.ndarray


def drawdown_series(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    peak = np.maximum.accumulate(values)
    return peak, values / peak - 1.0


def max_drawdown(dates: tuple[date, ...], values: np.ndarray) -> MaxDrawdown:
    peak, dd = drawdown_series(values)
    trough = int(np.argmin(dd))
    if dd[trough] >= 0.0:
        return MaxDrawdown(0.0, None, None, None, None, None, None, None, None)
    peak_idx = int(np.argmax(values[: trough + 1]))  # first index of the running peak
    after = np.nonzero(values[trough + 1 :] >= values[peak_idx])[0]
    rec = trough + 1 + int(after[0]) if after.size else None
    return MaxDrawdown(
        max_drawdown=float(dd[trough]),
        peak_date=dates[peak_idx],
        trough_date=dates[trough],
        recovery_date=dates[rec] if rec is not None else None,
        recovered=rec is not None,
        peak_to_trough_sessions=trough - peak_idx,
        trough_to_recovery_sessions=(rec - trough) if rec is not None else None,
        trough_to_recovery_days=(dates[rec] - dates[trough]).days if rec is not None else None,
        peak_to_recovery_days=(dates[rec] - dates[peak_idx]).days if rec is not None else None,
    )


def analyze(
    dates: tuple[date, ...],
    values: np.ndarray,
    *,
    annualization_factor: int,
    risk_free_rate: float,
    minimum_acceptable_return: float,
    min_periods: int,
) -> RiskResult:
    if len(dates) != len(values) or len(values) < 2:
        raise ValueError("risk analysis needs at least two aligned valuations")
    if not np.all(np.isfinite(values)) or np.any(values <= 0):
        raise ValueError("valuation series must be finite and positive")
    a = annualization_factor
    r = values[1:] / values[:-1] - 1.0
    n = int(r.size)
    reasons: dict[str, str] = {}
    vol = sharpe = sortino = dd_dev = None
    if n < min_periods:
        msg = f"Only {n} periodic returns; at least {min_periods} are required"
        reasons = {k: msg for k in ("volatility", "sharpe_ratio", "sortino_ratio", "downside_deviation")}
    else:
        mean = float(np.mean(r))
        std = float(np.std(r, ddof=1))
        vol = std * math.sqrt(a)
        if std > 0:
            sharpe = (mean - risk_free_rate / a) * a / vol
        else:
            reasons["sharpe_ratio"] = "Returns have zero volatility"
        mar = minimum_acceptable_return / a
        downside = np.minimum(r - mar, 0.0)
        dd_dev = float(math.sqrt(float(np.mean(downside**2))) * math.sqrt(a))
        if dd_dev > 0:
            sortino = (mean - mar) * a / dd_dev
        else:
            reasons["sortino_ratio"] = "No period returned below the minimum acceptable return"
    peak, dd = drawdown_series(values)
    return RiskResult(
        period_count=n, annualization_factor=a, volatility=vol, sharpe_ratio=sharpe,
        sortino_ratio=sortino, downside_deviation=dd_dev, unavailable_reasons=reasons,
        drawdown=max_drawdown(dates, values), running_peak=peak, drawdowns=dd,
    )
