"""Time-series alignment onto NYSE valuation sessions. No filling, no look-ahead.

Rules (valuation timestamp = the NYSE close of session D):
- Exchange-traded assets: the observation dated D itself. Missing -> the backtest is rejected.
- Crypto (24/7, daily UTC candles): the candle dated D-1. The candle dated D closes at 24:00 UTC,
  after the NYSE close, so it is never used; candle D-1 is the latest completed one. Missing -> rejected.
- NBU rate: the latest published rate with rate date <= D, at most `max_lookback_days` old.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

import numpy as np

from app.core.errors import ValidationAppError
from app.schemas.market_data import ExchangeRateObservation, PriceObservation
from app.schemas.portfolio import BacktestWarning

PriceBasis = Literal["adjusted_close", "close"]
_MAX_DATES_IN_DETAILS = 20

US_ALIGNMENT = "same NYSE session date"
CRYPTO_ALIGNMENT = "previous completed UTC daily candle (session date - 1 day)"
FX_ALIGNMENT = "latest NBU rate dated on or before the session date"


@dataclass(frozen=True)
class AssetSeries:
    symbol: str
    is_continuous: bool  # trades 24/7 with UTC daily candles (crypto)
    observations: list[PriceObservation]


@dataclass(frozen=True)
class AlignedData:
    sessions: list[date]
    symbols: list[str]
    prices: np.ndarray  # (T, N) valuation prices
    price_basis: dict[str, PriceBasis]
    price_source_dates: dict[str, list[date]]
    fx_rates: np.ndarray  # (T,)
    fx_rate_dates: list[date]
    warnings: list[BacktestWarning]


def source_date(session: date, is_continuous: bool) -> date:
    return session - timedelta(days=1) if is_continuous else session


def select_rate(
    observations: list[ExchangeRateObservation], on: date
) -> ExchangeRateObservation | None:
    """Latest supplied rate with date <= `on`; age is disclosed, never a reason to use a future rate."""
    dates = [o.date for o in observations]
    i = bisect_right(dates, on)
    if i == 0:
        return None
    chosen = observations[i - 1]
    return chosen


def align(
    sessions: list[date],
    assets: list[AssetSeries],
    fx_observations: list[ExchangeRateObservation],
    fx_stale_after_days: int,
) -> AlignedData:
    warnings: list[BacktestWarning] = []
    missing: list[dict[str, object]] = []
    columns: list[list[float]] = []
    basis: dict[str, PriceBasis] = {}
    source_dates: dict[str, list[date]] = {}

    for asset in assets:
        by_date = {o.date: o for o in asset.observations}
        wanted = [source_date(s, asset.is_continuous) for s in sessions]
        absent = [d for d in wanted if d not in by_date]
        if absent:
            missing.append({
                "symbol": asset.symbol,
                "missing_count": len(absent),
                "missing_dates": [d.isoformat() for d in absent[:_MAX_DATES_IN_DETAILS]],
            })
            continue
        rows = [by_date[d] for d in wanted]
        if asset.is_continuous:
            use: PriceBasis = "close"  # normalized available series; no dividends or splits
        else:
            no_adj = [r.date for r in rows if r.adjusted_close is None]
            use = "close" if no_adj else "adjusted_close"
            if no_adj:
                # Never mix adjusted and raw prices inside one series.
                warnings.append(BacktestWarning(
                    code="adjusted_close_unavailable", severity="warning", symbol=asset.symbol,
                    message="Adjusted close is missing on some sessions; raw close is used for the whole "
                            "series, so dividends are not reflected for this asset",
                    dates=no_adj[:_MAX_DATES_IN_DETAILS],
                ))
        basis[asset.symbol] = use
        source_dates[asset.symbol] = wanted
        columns.append([float(r.adjusted_close if use == "adjusted_close" else r.close) for r in rows])  # type: ignore[arg-type]

    if missing:
        raise ValidationAppError(
            "missing_market_data",
            "Required price observations are missing; the backtest was not calculated and nothing was filled",
            {"missing": missing},
        )

    ordered_fx = sorted(fx_observations, key=lambda o: o.date)
    rates: list[float] = []
    rate_dates: list[date] = []
    no_rate: list[date] = []
    stale: list[date] = []
    for s in sessions:
        chosen = select_rate(ordered_fx, s)
        if chosen is None:
            no_rate.append(s)
            continue
        rates.append(chosen.rate)
        rate_dates.append(chosen.date)
        if (s - chosen.date).days > fx_stale_after_days:
            stale.append(s)
    if no_rate:
        raise ValidationAppError(
            "missing_exchange_rate",
            "No official NBU rate is available on or shortly before some valuation dates",
            {
                "missing_count": len(no_rate),
                "missing_dates": [d.isoformat() for d in no_rate[:_MAX_DATES_IN_DETAILS]],
                            },
        )
    if stale:
        warnings.append(BacktestWarning(
            code="stale_exchange_rate", severity="warning", symbol="USD/UAH",
            message=f"The NBU rate used on these valuation dates is more than {fx_stale_after_days} days old",
            dates=stale[:_MAX_DATES_IN_DETAILS],
        ))

    return AlignedData(
        sessions=sessions,
        symbols=[a.symbol for a in assets],
        prices=np.array(columns, dtype=np.float64).T,
        price_basis=basis,
        price_source_dates=source_dates,
        fx_rates=np.array(rates, dtype=np.float64),
        fx_rate_dates=rate_dates,
        warnings=warnings,
    )
