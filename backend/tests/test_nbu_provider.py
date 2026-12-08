from datetime import date

import httpx
import pytest

from app.core.errors import ProviderError, ProviderTimeoutError
from app.providers.nbu import NbuExchangeRateProvider
from tests.conftest import nbu_row


def fetch(handler, start=date(2024, 1, 1), end=date(2024, 1, 10), currency="USD"):
    p = NbuExchangeRateProvider("https://nbu.test/exchange", 2, transport=httpx.MockTransport(handler))
    return p.fetch_rates(currency, start, end)


def test_normalizes_rates_and_preserves_dates():
    seen = {}

    def handler(r):
        seen["params"] = dict(r.url.params)
        return httpx.Response(200, json=[nbu_row("02.01.2024", 38.0144), nbu_row("01.01.2024", 38.002)])

    out = fetch(handler)
    assert [(o.date, o.rate) for o in out.observations] == [
        (date(2024, 1, 1), 38.002), (date(2024, 1, 2), 38.0144)
    ]
    assert out.observations[0].currency_code == "USD" and out.observations[0].source == "nbu"
    assert seen["params"]["start"] == "20240101" and seen["params"]["valcode"] == "usd"


def test_missing_dates_are_not_filled():
    out = fetch(lambda r: httpx.Response(200, json=[nbu_row("01.01.2024", 38.0), nbu_row("05.01.2024", 38.2)]))
    assert [o.date for o in out.observations] == [date(2024, 1, 1), date(2024, 1, 5)]


def test_rate_divided_by_units_when_rate_per_unit_missing():
    row = {"exchangedate": "01.01.2024", "cc": "USD", "rate": 3800.2, "units": 100}
    assert fetch(lambda r: httpx.Response(200, json=[row])).observations[0].rate == pytest.approx(38.002)


def test_invalid_rates_are_excluded():
    rows = [nbu_row("01.01.2024", 38.0), nbu_row("02.01.2024", 0), {"exchangedate": "03.01.2024", "cc": "USD", "rate_per_unit": "x"}]
    out = fetch(lambda r: httpx.Response(200, json=rows))
    assert [o.date for o in out.observations] == [date(2024, 1, 1)]
    assert out.warnings[0].code == "invalid_observation"


def test_wrong_currency_in_response_fails():
    with pytest.raises(ProviderError) as exc:
        fetch(lambda r: httpx.Response(200, json=[nbu_row("01.01.2024", 41.0, cc="EUR")]))
    assert exc.value.code == "provider_unexpected_currency"


@pytest.mark.parametrize("body", [{"a": 1}, ["x"], [{"exchangedate": "2024-01-01", "cc": "USD", "rate": 1}]])
def test_malformed(body):
    with pytest.raises(ProviderError) as exc:
        fetch(lambda r: httpx.Response(200, json=body))
    assert exc.value.code == "provider_malformed_response"


def test_http_error_and_timeout():
    with pytest.raises(ProviderError):
        fetch(lambda r: httpx.Response(500))

    def slow(r):
        raise httpx.ConnectTimeout("t", request=r)

    with pytest.raises(ProviderTimeoutError):
        fetch(slow)


def test_conflicting_duplicate_dates_fail():
    with pytest.raises(ProviderError):
        fetch(lambda r: httpx.Response(200, json=[nbu_row("01.01.2024", 38.0), nbu_row("01.01.2024", 39.0)]))
