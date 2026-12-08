"""Deterministic historical portfolio engine. Pure NumPy: no I/O, no HTTP, no rounding.

Calculation order for every valuation session t > t0:
  1. carry the holdings that were set at the previous close into session t;
  2. value them at session t's aligned closing prices  -> V_t (the session's return is theirs);
  3. only then, if t is a rebalancing session, replace holdings with w_i * V_t / P_{i,t}.
New holdings therefore affect returns from session t+1 on. No commissions are charged.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np


@dataclass(frozen=True)
class RebalanceEvent:
    date: date
    value_usd_before: float
    value_usd_after: float
    previous_weights: tuple[float, ...]
    target_weights: tuple[float, ...]


@dataclass(frozen=True)
class EngineResult:
    dates: tuple[date, ...]
    symbols: tuple[str, ...]
    initial_capital_usd: float
    initial_values_usd: np.ndarray  # (N,) allocation at t0
    values_usd: np.ndarray  # (T,)
    values_uah: np.ndarray  # (T,)
    daily_returns_usd: np.ndarray  # (T,), NaN at t0 (no prior valuation)
    daily_returns_uah: np.ndarray
    cumulative_returns_usd: np.ndarray  # (T,), 0 at t0
    cumulative_returns_uah: np.ndarray
    pnl_usd: np.ndarray  # (N,) sum over sessions of holdings * price change
    ending_values_usd: np.ndarray  # (N,) holdings after the last close
    ending_weights_before_rebalance: np.ndarray  # (N,) weights that valued the last session
    rebalances: tuple[RebalanceEvent, ...]


def convert_uah_to_usd(capital_uah: float, uah_per_usd: float) -> float:
    """Initial USD capital = initial UAH capital / UAH per USD."""
    if not (capital_uah > 0 and np.isfinite(capital_uah)):
        raise ValueError("capital must be positive and finite")
    if not (uah_per_usd > 0 and np.isfinite(uah_per_usd)):
        raise ValueError("exchange rate must be positive and finite")
    return capital_uah / uah_per_usd


def annualized_return(start_value: float, end_value: float, elapsed_days: int, days_per_year: float) -> float:
    """(end / start) ** (days_per_year / elapsed_days) - 1."""
    if start_value <= 0 or end_value <= 0 or elapsed_days <= 0:
        raise ValueError("annualized return needs positive values and elapsed time")
    return float((end_value / start_value) ** (days_per_year / elapsed_days) - 1.0)


def run_backtest(
    dates: list[date],
    symbols: list[str],
    prices: np.ndarray,
    fx: np.ndarray,
    weights: np.ndarray,
    initial_capital_uah: float,
    rebalance_dates: frozenset[date] | set[date],
) -> EngineResult:
    """`prices` is (T, N) aligned USD valuation prices; `fx` is (T,) UAH per USD; weights sum to 1."""
    prices = np.asarray(prices, dtype=np.float64)
    fx = np.asarray(fx, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    t_count, n = prices.shape if prices.ndim == 2 else (0, 0)
    if t_count < 1 or n < 1 or t_count != len(dates) or n != len(symbols):
        raise ValueError("prices must be a non-empty (sessions, assets) matrix matching dates and symbols")
    if fx.shape != (t_count,) or weights.shape != (n,):
        raise ValueError("fx and weights do not match the price matrix")
    if not (np.isfinite(prices).all() and (prices > 0).all()):
        raise ValueError("prices must be positive and finite")
    if not (np.isfinite(fx).all() and (fx > 0).all()):
        raise ValueError("exchange rates must be positive and finite")
    if not np.isfinite(weights).all() or (weights < 0).any() or abs(float(weights.sum()) - 1.0) > 1e-9:
        raise ValueError("weights must be non-negative and sum to 1")
    if any(b <= a for a, b in zip(dates, dates[1:])):
        raise ValueError("dates must be strictly increasing")

    capital_usd = convert_uah_to_usd(initial_capital_uah, float(fx[0]))
    initial_values = capital_usd * weights
    holdings = initial_values / prices[0]  # fractional units, set at the t0 close

    values = np.empty(t_count, dtype=np.float64)
    values[0] = capital_usd
    pnl = np.zeros(n, dtype=np.float64)
    last_weights = weights.copy()
    events: list[RebalanceEvent] = []

    for t in range(1, t_count):
        pnl += holdings * (prices[t] - prices[t - 1])
        asset_values = holdings * prices[t]
        value = float(asset_values.sum())
        values[t] = value
        last_weights = asset_values / value
        if dates[t] in rebalance_dates:
            holdings = weights * value / prices[t]
            events.append(
                RebalanceEvent(
                    date=dates[t],
                    value_usd_before=value,
                    value_usd_after=float((holdings * prices[t]).sum()),
                    previous_weights=tuple(float(x) for x in last_weights),
                    target_weights=tuple(float(x) for x in weights),
                )
            )

    values_uah = values * fx
    daily_usd = np.full(t_count, np.nan)
    daily_uah = np.full(t_count, np.nan)
    if t_count > 1:
        daily_usd[1:] = values[1:] / values[:-1] - 1.0
        daily_uah[1:] = values_uah[1:] / values_uah[:-1] - 1.0

    return EngineResult(
        dates=tuple(dates),
        symbols=tuple(symbols),
        initial_capital_usd=capital_usd,
        initial_values_usd=initial_values,
        values_usd=values,
        values_uah=values_uah,
        daily_returns_usd=daily_usd,
        daily_returns_uah=daily_uah,
        cumulative_returns_usd=values / values[0] - 1.0,
        cumulative_returns_uah=values_uah / values_uah[0] - 1.0,
        pnl_usd=pnl,
        ending_values_usd=holdings * prices[-1],
        ending_weights_before_rebalance=last_weights,
        rebalances=tuple(events),
    )
