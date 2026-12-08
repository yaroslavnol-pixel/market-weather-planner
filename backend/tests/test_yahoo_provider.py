from datetime import date

import httpx
import pytest

from app.core.errors import NoDataError, ProviderError, ProviderTimeoutError
from app.providers.yahoo import YahooFinanceProvider
from tests.conftest import ts, yahoo_payload


def provider(handler) -> YahooFinanceProvider:
    return YahooFinanceProvider("https://yahoo.test/chart", 2, transport=httpx.MockTransport(handler))


def fetch(handler, start=date(2024, 1, 2), end=date(2024, 1, 5)):
    return provider(handler).fetch_daily_prices("SPY", "SPY", start, end)


def test_normalizes_bars_with_raw_and_adjusted_close():
    payload = yahoo_payload(
        [ts(2024, 1, 2), ts(2024, 1, 3)],
        [472.2, 470.4], [473.7, 471.2], [470.5, 468.2], [472.6, 468.8],
        adj=[462.1, 458.4], vol=[123, 456],
    )
    seen = {}

    def handler(r):
        seen["url"] = str(r.url)
        return httpx.Response(200, json=payload)

    out = fetch(handler)
    assert [o.date for o in out.observations] == [date(2024, 1, 2), date(2024, 1, 3)]
    first = out.observations[0]
    assert (first.open, first.high, first.low, first.close) == (472.2, 473.7, 470.5, 472.6)
    assert first.adjusted_close == 462.1 and first.close != first.adjusted_close
    assert first.volume == 123 and first.currency == "USD" and first.provider == "yahoo_finance"
    assert first.retrieved_at.tzinfo is not None
    assert out.warnings == []
    assert "/chart/SPY" in seen["url"] and "interval=1d" in seen["url"]


def test_trading_date_uses_exchange_timezone():
    # 2024-01-02 03:00 UTC is still 2024-01-01 in New York.
    payload = yahoo_payload([ts(2024, 1, 2, 3, 0)], [1], [1], [1], [1])
    out = fetch(lambda r: httpx.Response(200, json=payload), start=date(2024, 1, 1))
    assert out.observations[0].date == date(2024, 1, 1)


def test_missing_values_are_excluded_and_reported_not_filled():
    payload = yahoo_payload(
        [ts(2024, 1, 2), ts(2024, 1, 3), ts(2024, 1, 4)],
        [10, None, 12], [11, None, 13], [9, None, 11], [10.5, None, 12.5],
    )
    out = fetch(lambda r: httpx.Response(200, json=payload))
    assert [o.date for o in out.observations] == [date(2024, 1, 2), date(2024, 1, 4)]
    w = {x.code: x for x in out.warnings}
    assert w["incomplete_observation"].dates == [date(2024, 1, 3)]


def test_null_adjusted_close_and_volume_stay_null():
    payload = yahoo_payload([ts(2024, 1, 2)], [10], [11], [9], [10.5], adj=[None], vol=[None])
    obs = fetch(lambda r: httpx.Response(200, json=payload)).observations[0]
    assert obs.adjusted_close is None and obs.volume is None


def test_invalid_values_are_rejected():
    payload = yahoo_payload(
        [ts(2024, 1, 2), ts(2024, 1, 3), ts(2024, 1, 4)],
        [10, -1, 10], [11, 11, 8], [9, 9, 9], [10.5, 10, 10],
    )
    out = fetch(lambda r: httpx.Response(200, json=payload))
    assert [o.date for o in out.observations] == [date(2024, 1, 2)]
    w = {x.code: x for x in out.warnings}
    assert w["invalid_observation"].dates == [date(2024, 1, 3), date(2024, 1, 4)]


def test_unsorted_and_identical_duplicates_are_sorted_and_collapsed():
    payload = yahoo_payload(
        [ts(2024, 1, 3), ts(2024, 1, 2), ts(2024, 1, 3)],
        [12, 10, 12], [13, 11, 13], [11, 9, 11], [12.5, 10.5, 12.5],
    )
    out = fetch(lambda r: httpx.Response(200, json=payload))
    assert [o.date for o in out.observations] == [date(2024, 1, 2), date(2024, 1, 3)]
    assert out.warnings[0].code == "duplicate_date"


def test_conflicting_duplicates_fail():
    payload = yahoo_payload(
        [ts(2024, 1, 2), ts(2024, 1, 2)], [10, 10], [11, 11], [9, 9], [10.5, 10.6],
    )
    with pytest.raises(ProviderError) as exc:
        fetch(lambda r: httpx.Response(200, json=payload))
    assert exc.value.code == "provider_conflicting_data"


@pytest.mark.parametrize("body", [{"nope": 1}, {"chart": {"result": []}}, [1, 2],
                                  {"chart": {"result": [{"meta": {"currency": "USD"}, "timestamp": [1], "indicators": {}}]}}])
def test_malformed_response(body):
    with pytest.raises(ProviderError) as exc:
        fetch(lambda r: httpx.Response(200, json=body))
    assert exc.value.code == "provider_malformed_response"


def test_invalid_json():
    with pytest.raises(ProviderError):
        fetch(lambda r: httpx.Response(200, text="<html>"))


def test_upstream_not_found_is_no_data():
    with pytest.raises(NoDataError):
        fetch(lambda r: httpx.Response(404, json={"chart": {"result": None, "error": {"code": "Not Found"}}}))


def test_http_error_and_timeout_and_network_failure():
    with pytest.raises(ProviderError) as e1:
        fetch(lambda r: httpx.Response(503))
    assert e1.value.code == "provider_http_error"

    def timeout(r):
        raise httpx.ReadTimeout("slow", request=r)

    with pytest.raises(ProviderTimeoutError):
        fetch(timeout)

    def down(r):
        raise httpx.ConnectError("down", request=r)

    with pytest.raises(ProviderError) as e2:
        fetch(down)
    assert e2.value.code == "provider_unreachable"


def test_non_usd_quote_is_rejected():
    payload = yahoo_payload([ts(2024, 1, 2)], [1], [1], [1], [1], currency="EUR")
    with pytest.raises(ProviderError) as exc:
        fetch(lambda r: httpx.Response(200, json=payload))
    assert exc.value.code == "provider_unexpected_currency"


def test_range_without_trading_days_returns_empty():
    body = {"chart": {"result": [{"meta": {"currency": "USD"}, "indicators": {"quote": [{}]}}], "error": None}}
    out = fetch(lambda r: httpx.Response(200, json=body))
    assert out.observations == []
