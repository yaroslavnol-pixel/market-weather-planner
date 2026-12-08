"""Calendar and alignment rules. Synthetic observations; the real XNYS calendar (offline)."""

from datetime import date, datetime, timezone

import pytest

from app.core.errors import ValidationAppError
from app.domain.calendar import XnysCalendar, first_sessions_of_months
from app.schemas.market_data import ExchangeRateObservation, PriceObservation
from app.services.alignment import AssetSeries, align, select_rate, source_date

NOW = datetime(2024, 12, 31, tzinfo=timezone.utc)
CAL = XnysCalendar()


def px(symbol: str, d: date, close: float, adj: float | None = None) -> PriceObservation:
    return PriceObservation(
        symbol=symbol, date=d, open=close, high=close, low=close, close=close,
        adjusted_close=adj, volume=1, currency="USD", provider="test", retrieved_at=NOW,
    )


def rate(d: date, value: float) -> ExchangeRateObservation:
    return ExchangeRateObservation(date=d, currency_code="USD", rate=value, retrieved_at=NOW)


def test_xnys_sessions_skip_weekends_and_holidays():
    s = CAL.sessions(date(2024, 1, 1), date(2024, 1, 16))
    assert date(2024, 1, 1) not in s  # New Year's Day
    assert date(2024, 1, 15) not in s  # Martin Luther King Jr. Day (a Monday)
    assert date(2024, 1, 6) not in s and date(2024, 1, 7) not in s
    assert s[0] == date(2024, 1, 2) and s[-1] == date(2024, 1, 16) and len(s) == 10
    assert date(2024, 3, 29) not in CAL.sessions(date(2024, 3, 25), date(2024, 4, 1))  # Good Friday


def test_session_close_handles_early_closes_and_dst():
    assert CAL.session_close(date(2024, 1, 2)) == datetime(2024, 1, 2, 21, 0, tzinfo=timezone.utc)
    assert CAL.session_close(date(2024, 7, 1)) == datetime(2024, 7, 1, 20, 0, tzinfo=timezone.utc)
    assert CAL.session_close(date(2024, 11, 29)) == datetime(2024, 11, 29, 18, 0, tzinfo=timezone.utc)


def test_first_session_of_each_month_comes_from_the_calendar():
    firsts = first_sessions_of_months(CAL, date(2024, 1, 10), date(2024, 9, 30))
    # Jan 2 is before the range; Jun 1 2024 is a Saturday; Sep 2 2024 is Labor Day.
    assert firsts == [
        date(2024, 2, 1), date(2024, 3, 1), date(2024, 4, 1), date(2024, 5, 1),
        date(2024, 6, 3), date(2024, 7, 1), date(2024, 8, 1), date(2024, 9, 3),
    ]
    # A range starting mid-month must not treat its own first session as the month's first.
    assert first_sessions_of_months(CAL, date(2024, 1, 10), date(2024, 1, 31)) == []


def test_bitcoin_uses_the_previous_completed_utc_candle():
    assert source_date(date(2024, 1, 31), is_continuous=True) == date(2024, 1, 30)
    assert source_date(date(2024, 1, 31), is_continuous=False) == date(2024, 1, 31)
    sessions = [date(2024, 1, 30), date(2024, 1, 31)]
    btc = AssetSeries("BTC-USD", True, [
        px("BTC-USD", date(2024, 1, 29), 43_000), px("BTC-USD", date(2024, 1, 30), 42_000),
        px("BTC-USD", date(2024, 1, 31), 99_999),  # closes after the Jan 31 NYSE close: must be ignored
    ])
    fx = [rate(date(2024, 1, 30), 38.0), rate(date(2024, 1, 31), 38.1)]
    a = align(sessions, [btc], fx, 4)
    assert a.prices[:, 0].tolist() == [43_000.0, 42_000.0]
    assert a.price_source_dates["BTC-USD"] == [date(2024, 1, 29), date(2024, 1, 30)]
    assert a.price_basis["BTC-USD"] == "close"


def test_us_assets_use_adjusted_close_of_the_same_session_and_keep_raw_separate():
    sessions = [date(2024, 1, 30), date(2024, 1, 31)]
    obs = [px("SPY", sessions[0], 490, 480), px("SPY", sessions[1], 485, 476)]
    a = align(sessions, [AssetSeries("SPY", False, obs)], [rate(sessions[0], 38.0)], 4)
    assert a.prices[:, 0].tolist() == [480.0, 476.0] and a.price_basis["SPY"] == "adjusted_close"
    assert [o.close for o in obs] == [490, 485]  # source rows untouched


def test_missing_adjusted_close_switches_whole_series_to_raw_with_warning():
    sessions = [date(2024, 1, 30), date(2024, 1, 31)]
    obs = [px("SPY", sessions[0], 490, 480), px("SPY", sessions[1], 485, None)]
    a = align(sessions, [AssetSeries("SPY", False, obs)], [rate(sessions[0], 38.0)], 4)
    assert a.prices[:, 0].tolist() == [490.0, 485.0] and a.price_basis["SPY"] == "close"
    assert [w.code for w in a.warnings] == ["adjusted_close_unavailable"]


def test_missing_session_price_rejects_the_backtest_without_filling():
    sessions = [date(2024, 1, 30), date(2024, 1, 31), date(2024, 2, 1)]
    obs = [px("SPY", sessions[0], 490, 480), px("SPY", sessions[2], 485, 476)]
    with pytest.raises(ValidationAppError) as exc:
        align(sessions, [AssetSeries("SPY", False, obs)], [rate(sessions[0], 38.0)], 4)
    assert exc.value.code == "missing_market_data"
    assert exc.value.details["missing"] == [
        {"symbol": "SPY", "missing_count": 1, "missing_dates": ["2024-01-31"]}
    ]


def test_rate_selection_never_uses_a_future_rate():
    rates = [rate(date(2024, 1, 26), 37.5), rate(date(2024, 1, 29), 37.8), rate(date(2024, 2, 1), 39.0)]
    assert select_rate(rates, date(2024, 1, 29)).rate == 37.8
    # Jan 30/31 have no publication: the Jan 29 rate is used, not the later Feb 1 one.
    assert select_rate(rates, date(2024, 1, 31)).date == date(2024, 1, 29)
    # Weekend / holiday: Saturday and Sunday take Friday's rate.
    assert select_rate(rates, date(2024, 1, 27)).date == date(2024, 1, 26)
    assert select_rate(rates, date(2024, 1, 28)).rate == 37.5
    assert select_rate(rates, date(2024, 1, 25)) is None  # only future rates exist
    assert select_rate(rates, date(2024, 3, 1)).date == date(2024, 2, 1)  # old but latest; never fabricate a rate


def test_missing_and_stale_exchange_rates():
    sessions = [date(2024, 1, 30), date(2024, 1, 31)]
    spy = AssetSeries("SPY", False, [px("SPY", s, 490, 480) for s in sessions])
    with pytest.raises(ValidationAppError) as exc:
        align(sessions, [spy], [rate(date(2024, 2, 1), 39.0)], 4)
    assert exc.value.code == "missing_exchange_rate"
    a = align(sessions, [spy], [rate(date(2024, 1, 24), 37.0)], 4)
    assert a.fx_rate_dates == [date(2024, 1, 24)] * 2
    assert [w.code for w in a.warnings] == ["stale_exchange_rate"]
