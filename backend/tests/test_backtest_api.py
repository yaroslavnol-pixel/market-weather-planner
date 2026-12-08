"""POST /api/v1/portfolio/backtest with mocked providers (no network). Expected values by hand.

Sessions 2024-01-30, 01-31, 02-01, 02-02 (real XNYS); Feb 1 is the first session of February.
SPY adjusted close 100, 110, 121, 121; BTC candles Jan 29..Feb 1 close 50, 50, 45, 45
(used one day later). 50/50, 80 000 UAH at 40 -> 2 000 USD:
  Jan 30: 2000   Jan 31: 1100 + 1000 = 2100   Feb 1: 1210 + 900 = 2110 -> rebalance to 1055 / 1055
  Feb 2: 1055 + 1055 = 2110.  NBU: Jan 30 = 40, Jan 31 none (-> 40), Feb 1 = 42, Feb 2 = 42.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.backtest import BacktestService
from tests.conftest import nbu_row, ts, yahoo_payload

SPY_ROWS = {date(2024, 1, 30): 100.0, date(2024, 1, 31): 110.0, date(2024, 2, 1): 121.0, date(2024, 2, 2): 121.0}
BTC_ROWS = {
    date(2024, 1, 29): 50.0, date(2024, 1, 30): 50.0, date(2024, 1, 31): 45.0, date(2024, 2, 1): 45.0,
    date(2024, 2, 2): 9_999.0,  # must never be used for the Feb 2 valuation
}
NBU_ROWS = {date(2024, 1, 26): 39.0, date(2024, 1, 30): 40.0, date(2024, 2, 1): 42.0, date(2024, 2, 2): 42.0}


def yahoo_handler(data: dict[str, dict[date, float]], raw_factor: float = 1.25):
    def handler(request: httpx.Request) -> httpx.Response:
        symbol = urlparse(str(request.url)).path.rsplit("/", 1)[-1]
        q = parse_qs(urlparse(str(request.url)).query)
        lo, hi = int(q["period1"][0]), int(q["period2"][0])
        crypto = symbol == "BTC-USD"
        rows = [
            (ts(d.year, d.month, d.day, 0 if crypto else 14, 0 if crypto else 30), v)
            for d, v in sorted(data.get(symbol, {}).items())
        ]
        rows = [(t, v) for t, v in rows if lo <= t < hi]
        if not rows:
            return httpx.Response(200, json={"chart": {"result": [{"meta": {"currency": "USD"}}], "error": None}})
        adj = [v for _, v in rows]
        raw = adj if crypto else [v * raw_factor for v in adj]  # raw close differs from adjusted
        return httpx.Response(200, json=yahoo_payload(
            [t for t, _ in rows], raw, raw, raw, raw, adj=adj, tz="UTC" if crypto else "America/New_York",
        ))
    return handler


def nbu_handler(data: dict[date, float]):
    def handler(request: httpx.Request) -> httpx.Response:
        q = parse_qs(urlparse(str(request.url)).query)
        lo = datetime.strptime(q["start"][0], "%Y%m%d").date()
        hi = datetime.strptime(q["end"][0], "%Y%m%d").date()
        return httpx.Response(200, json=[
            nbu_row(d.strftime("%d.%m.%Y"), v) for d, v in sorted(data.items()) if lo <= d <= hi
        ])
    return handler


BODY = {
    "initial_capital_uah": 80_000,
    "start_date": "2024-01-30",
    "end_date": "2024-02-02",
    "base_currency": "UAH",
    "rebalancing_frequency": "monthly",
    "allocations": [{"symbol": "SPY", "weight": 0.5}, {"symbol": "BTC-USD", "weight": 0.5}],
}


@pytest.fixture
def api(make_service):
    def _api(yahoo=None, nbu=None, now=None):
        svc, ycalls, ncalls = make_service(
            yahoo=yahoo or yahoo_handler({"SPY": SPY_ROWS, "BTC-USD": BTC_ROWS}),
            nbu=nbu or nbu_handler(NBU_ROWS),
        )
        bt = BacktestService(svc, now=now) if now else BacktestService(svc)
        app = create_app(Settings(), market_data=svc, backtest=bt)
        return TestClient(app, raise_server_exceptions=False), ycalls, ncalls
    return _api


def post(c: TestClient, **overrides):
    return c.post("/api/v1/portfolio/backtest", json={**BODY, **overrides})


def test_successful_backtest_matches_hand_calculation(api):
    c, ycalls, ncalls = api()
    r = post(c)
    assert r.status_code == 200, r.text
    b = r.json()
    m, s = b["metadata"], b["summary"]
    assert m["initial_capital_uah"] == 80_000 and m["initial_capital_usd"] == pytest.approx(2000.0)
    assert m["initial_exchange_rate"] == {
        "rate": 40.0, "rate_date": "2024-01-30", "valuation_date": "2024-01-30", "source": "nbu"
    }
    assert m["effective_range"] == {"start_date": "2024-01-30", "end_date": "2024-02-02"}
    assert m["rebalancing"]["commission_rate"] == 0 and m["methodology_version"] == "backtest-1.0"
    assert m["price_provider"] == "yahoo_finance" and m["exchange_rate_provider"] == "nbu"
    assert len(m["backtest_id"]) == 32

    ts_ = b["time_series"]
    assert [p["date"] for p in ts_] == ["2024-01-30", "2024-01-31", "2024-02-01", "2024-02-02"]
    assert [p["value_usd"] for p in ts_] == pytest.approx([2000.0, 2100.0, 2110.0, 2110.0])
    assert [p["value_uah"] for p in ts_] == pytest.approx([80_000.0, 84_000.0, 88_620.0, 88_620.0])
    # Jan 31 has no NBU publication: the Jan 30 rate is carried, never the later Feb 1 rate.
    assert [p["exchange_rate_date"] for p in ts_] == ["2024-01-30", "2024-01-30", "2024-02-01", "2024-02-02"]
    assert ts_[0]["daily_return_usd"] is None and ts_[0]["cumulative_return_usd"] == 0
    assert ts_[1]["daily_return_usd"] == pytest.approx(0.05)
    assert ts_[2]["daily_return_uah"] == pytest.approx(88_620 / 84_000 - 1)

    assert s["final_value_usd"] == pytest.approx(2110.0) and s["final_value_uah"] == pytest.approx(88_620.0)
    assert s["total_return_usd"] == pytest.approx(0.055)
    assert s["total_return_uah"] == pytest.approx(0.10775)
    assert s["exchange_rate_change"] == pytest.approx(0.05)
    assert s["valuation_count"] == 4 and s["rebalancing_count"] == 1
    assert s["annualized_return_usd"] is None and s["annualized_return_unavailable_reason"]

    (e,) = b["rebalancing_history"]
    assert e["date"] == "2024-02-01"
    assert e["value_usd_before"] == pytest.approx(2110.0) and e["value_usd_after"] == pytest.approx(2110.0)
    assert [w["weight"] for w in e["previous_weights"]] == pytest.approx([1210 / 2110, 900 / 2110])
    assert [w["weight"] for w in e["target_weights"]] == [0.5, 0.5]

    spy, btc = b["contributions"]
    assert spy["price_basis"] == "adjusted_close" and btc["price_basis"] == "close"
    assert spy["profit_usd"] == pytest.approx(210.0) and btc["profit_usd"] == pytest.approx(-100.0)
    assert spy["contribution_to_return_usd"] + btc["contribution_to_return_usd"] == pytest.approx(0.055)
    assert spy["ending_value_usd"] == pytest.approx(1055.0)

    assert [w["code"] for w in b["warnings"]] == ["publication_time_unknown"]
    assert {d["symbol"] for d in b["data_sources"]} == {"SPY", "BTC-USD", "USD/UAH"}
    # One request per asset and one for the rate; nothing downloaded twice.
    assert len(ycalls.requests) == 2 and len(ncalls.requests) == 1
    for forbidden in ("tax", "var", "cvar", "monte_carlo", "stress"):
        assert forbidden not in b and forbidden not in s


def test_second_run_reuses_the_cache(api):
    c, ycalls, ncalls = api()
    first, second = post(c).json(), post(c).json()
    assert len(ycalls.requests) == 2 and len(ncalls.requests) == 1
    assert all(d["cache_hit"] for d in second["data_sources"])
    assert first["time_series"] == second["time_series"]
    assert first["metadata"]["backtest_id"] != second["metadata"]["backtest_id"]


def test_start_on_weekend_uses_next_session_and_latest_earlier_rate(api):
    spy = {date(2024, 1, 29): 100.0, **SPY_ROWS}
    btc = {date(2024, 1, 28): 50.0, **BTC_ROWS}
    c, _, _ = api(yahoo=yahoo_handler({"SPY": spy, "BTC-USD": btc}))
    b = post(c, start_date="2024-01-27").json()  # Saturday
    assert b["metadata"]["effective_range"]["start_date"] == "2024-01-29"
    # Monday Jan 29 has no rate in the fixture: Friday Jan 26 (39.0) is the latest on or before it.
    assert b["metadata"]["initial_exchange_rate"]["rate_date"] == "2024-01-26"
    assert b["metadata"]["initial_exchange_rate"]["valuation_date"] == "2024-01-29"
    assert b["metadata"]["initial_capital_usd"] == pytest.approx(80_000 / 39.0)
    assert "start_date_adjusted" in [w["code"] for w in b["warnings"]]


def test_first_session_without_prices_is_rejected_not_skipped(api):
    c, _, _ = api()  # fixtures have no Jan 29 SPY row
    r = post(c, start_date="2024-01-27")
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_market_data"


@pytest.mark.parametrize("allocations,code", [
    ([{"symbol": "SPY", "weight": 0.5}, {"symbol": "BTC-USD", "weight": 0.4}], "invalid_allocation"),
    ([{"symbol": "SPY", "weight": 0.7}, {"symbol": "BTC-USD", "weight": 0.4}], "invalid_allocation"),
    ([{"symbol": "SPY", "weight": 1.2}, {"symbol": "BTC-USD", "weight": -0.2}], "invalid_allocation"),
    ([{"symbol": "SPY", "weight": 0.5}, {"symbol": "SPY", "weight": 0.5}], "invalid_allocation"),
    ([{"symbol": "SPY", "weight": 0.5}, {"symbol": "AAPL", "weight": 0.5}], "unsupported_symbol"),
    ([], "validation_error"),
])
def test_invalid_allocations_are_rejected_not_normalized(api, allocations, code):
    c, ycalls, ncalls = api()
    r = post(c, allocations=allocations)
    assert r.status_code == 422 and r.json()["error"]["code"] == code
    assert set(r.json()["error"]) == {"code", "message", "request_id", "details"}
    assert ycalls.requests == [] and ncalls.requests == []


def test_weights_within_floating_point_tolerance_are_accepted(api):
    c, _, _ = api()
    r = post(c, allocations=[{"symbol": "SPY", "weight": 0.1 + 0.2 + 0.2}, {"symbol": "BTC-USD", "weight": 0.5}])
    assert r.status_code == 200
    assert r.json()["time_series"][0]["value_usd"] == pytest.approx(2000.0)


@pytest.mark.parametrize("overrides,code", [
    ({"initial_capital_uah": 0}, "validation_error"),
    ({"initial_capital_uah": -100}, "validation_error"),
    ({"start_date": "2024-02-02", "end_date": "2024-01-30"}, "invalid_date_range"),
    ({"end_date": "2025-06-01"}, "invalid_date_range"),  # after the service's "today"
    ({"start_date": "1995-01-01"}, "date_range_too_large"),
    ({"start_date": "2024-01-27", "end_date": "2024-01-28"}, "insufficient_trading_sessions"),  # weekend
    ({"start_date": "2024-01-30", "end_date": "2024-01-30"}, "insufficient_trading_sessions"),
    ({"rebalancing_frequency": "weekly"}, "validation_error"),
    ({"base_currency": "EUR"}, "validation_error"),
    ({"leverage": 2}, "validation_error"),
])
def test_invalid_configuration(api, overrides, code):
    c, ycalls, _ = api()
    r = post(c, **overrides)
    assert r.status_code == 422 and r.json()["error"]["code"] == code
    assert ycalls.requests == []


def test_missing_asset_observation_fails_with_details(api):
    spy = {d: v for d, v in SPY_ROWS.items() if d != date(2024, 1, 31)}
    c, _, _ = api(yahoo=yahoo_handler({"SPY": spy, "BTC-USD": BTC_ROWS}))
    r = post(c)
    err = r.json()["error"]
    assert r.status_code == 422 and err["code"] == "missing_market_data"
    assert err["details"]["missing"] == [{"symbol": "SPY", "missing_count": 1, "missing_dates": ["2024-01-31"]}]
    assert "time_series" not in r.json()


def test_asset_without_any_data_fails(api):
    c, _, _ = api(yahoo=yahoo_handler({"SPY": SPY_ROWS}))
    r = post(c)
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_market_data"


def test_missing_exchange_rate_fails(api):
    c, _, _ = api(nbu=nbu_handler({date(2024, 2, 1): 42.0, date(2024, 2, 2): 42.0}))  # none on/before Jan 30
    r = post(c)
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_exchange_rate"
    c2, _, _ = api(nbu=nbu_handler({}))
    assert post(c2).json()["error"]["code"] == "missing_exchange_rate"


def test_provider_failure_is_an_error_not_a_partial_result(api):
    def boom(request: httpx.Request) -> httpx.Response:
        if "BTC-USD" in str(request.url):
            return httpx.Response(500)
        return yahoo_handler({"SPY": SPY_ROWS})(request)

    c, _, _ = api(yahoo=boom)
    r = post(c)
    assert r.status_code == 502 and r.json()["error"]["code"] == "provider_http_error"
    assert "Traceback" not in r.text and "time_series" not in r.text

    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    c2, _, _ = api(nbu=slow)
    r2 = post(c2)
    assert r2.status_code == 504 and r2.json()["error"]["code"] == "provider_timeout"


def test_session_that_has_not_closed_is_excluded(api):
    # 20:00 UTC on Feb 2 is one hour before the NYSE close.
    c, _, _ = api(now=lambda: datetime(2024, 2, 2, 20, 0, tzinfo=timezone.utc))
    b = post(c).json()
    assert [p["date"] for p in b["time_series"]] == ["2024-01-30", "2024-01-31", "2024-02-01"]
    assert {"incomplete_session_excluded", "end_date_adjusted"} <= {w["code"] for w in b["warnings"]}


def test_annualized_return_reported_for_periods_of_a_year_or_more():
    from app.domain.calendar import XnysCalendar

    class Market:  # minimal stand-in: flat prices, rate 40 -> 44 over the period
        class settings:  # noqa: N801
            max_history_days = 7320

        def today(self):
            return date(2024, 12, 31)

        def price_history(self, symbol, lo, hi):
            from app.schemas.market_data import CacheInfo, DateRange, MarketDataHistoryResponse, PriceObservation
            from app.services.asset_catalog import find_asset, to_out
            from datetime import timedelta
            now = datetime(2024, 12, 31, tzinfo=timezone.utc)
            days = [lo + timedelta(days=i) for i in range((hi - lo).days + 1)]
            obs = [PriceObservation(symbol=symbol, date=d, open=10, high=10, low=10, close=10, adjusted_close=10,
                                    volume=1, currency="USD", provider="t", retrieved_at=now) for d in days]
            return MarketDataHistoryResponse(
                symbol=symbol, asset=to_out(find_asset(symbol)), provider="t",
                requested_range=DateRange(start_date=lo, end_date=hi),
                actual_range=DateRange(start_date=lo, end_date=hi), observation_count=len(obs),
                data_status="complete", warnings=[], retrieved_at=now, cache=CacheInfo(hit=False), observations=obs)

        def exchange_rate_history(self, currency, lo, hi):
            from app.schemas.market_data import CacheInfo, DateRange, ExchangeRateHistoryResponse, ExchangeRateObservation
            now = datetime(2024, 12, 31, tzinfo=timezone.utc)
            obs = [ExchangeRateObservation(date=date(2023, 1, 3), currency_code="USD", rate=40.0, retrieved_at=now),
                   ExchangeRateObservation(date=date(2024, 1, 3), currency_code="USD", rate=44.0, retrieved_at=now)]
            # Fill business days in between at 40 so no lookup exceeds the lookback window.
            from datetime import timedelta
            d = date(2023, 1, 4)
            while d < date(2024, 1, 3):
                obs.append(ExchangeRateObservation(date=d, currency_code="USD", rate=40.0, retrieved_at=now))
                d += timedelta(days=1)
            obs.sort(key=lambda o: o.date)
            return ExchangeRateHistoryResponse(
                currency="USD", requested_range=DateRange(start_date=lo, end_date=hi),
                actual_range=DateRange(start_date=obs[0].date, end_date=obs[-1].date),
                observation_count=len(obs), data_status="complete", warnings=[], retrieved_at=now,
                cache=CacheInfo(hit=False), observations=obs)

    from app.schemas.portfolio import BacktestRequest
    svc = BacktestService(Market(), XnysCalendar())  # type: ignore[arg-type]
    res = svc.run(BacktestRequest(
        initial_capital_uah=40_000, start_date=date(2023, 1, 3), end_date=date(2024, 1, 3),
        allocations=[{"symbol": "SPY", "weight": 1.0}],
    ))
    assert res.summary.total_return_usd == pytest.approx(0.0)
    assert res.summary.annualized_return_usd == pytest.approx(0.0)
    assert res.summary.total_return_uah == pytest.approx(0.10)
    assert res.summary.annualized_return_uah == pytest.approx(1.10 ** (365.25 / 365) - 1)
    assert res.summary.rebalancing_count == 12  # Feb 2023 .. Jan 2024; Jan 3 2023 is the initial allocation
    assert res.rebalancing_history[-1].date == date(2024, 1, 2)


def test_initial_rate_older_than_prefetch_is_found_without_overlapping_downloads(api):
    c, _, ncalls = api(nbu=nbu_handler({date(2024, 1, 3): 40.0}))
    r = post(c)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["metadata"]["initial_exchange_rate"]["rate_date"] == "2024-01-03"
    assert b["metadata"]["initial_capital_usd"] == pytest.approx(2000.0)
    assert [p["exchange_rate_date"] for p in b["time_series"]] == ["2024-01-03"] * 4
    assert "stale_exchange_rate" in [w["code"] for w in b["warnings"]]
    assert len(ncalls.requests) == 2
    initial = ncalls.requests[0].url.params
    older = ncalls.requests[1].url.params
    assert older["end"] < initial["start"]
    assert len([s for s in b["data_sources"] if s["kind"] == "exchange_rate"]) == 1  # empty first window isn't a source


def test_extreme_weights_rejected_as_validation_not_internal_error(api):
    c, ycalls, _ = api()
    r = post(c, allocations=[{"symbol": "SPY", "weight": 1e308}, {"symbol": "BTC-USD", "weight": 1e308}])
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_allocation"
    assert ycalls.requests == []


def test_backtest_includes_risk_from_the_valuation_series(api):
    c, _, _ = api()
    body = post(c).json()
    risk = body["risk"]
    assert risk["assumptions"]["annualization_factor"] == 252
    assert risk["assumptions"]["risk_free_rate"] == 0.0
    usd = [p["value_usd"] for p in body["time_series"]]
    assert [p["value_usd"] for p in risk["drawdown_series"]] == usd
    assert risk["usd"]["period_count"] == len(usd) - 1
    # 4 sessions -> 3 returns < 20 minimum: ratios are null with a reason, never filled.
    assert risk["usd"]["volatility"] is None and "volatility" in risk["usd"]["unavailable_reasons"]
    assert risk["usd"]["drawdown"]["max_drawdown"] <= 0
