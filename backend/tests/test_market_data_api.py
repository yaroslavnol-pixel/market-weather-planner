import httpx
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import nbu_row, ts, yahoo_payload

SPY = yahoo_payload(
    [ts(2024, 1, 2), ts(2024, 1, 3)], [472.2, 470.4], [473.7, 471.2], [470.5, 468.2], [472.6, 468.8],
    adj=[462.1, 458.4],
)


def client(svc) -> TestClient:
    return TestClient(create_app(svc.settings, market_data=svc), raise_server_exceptions=False)


def get_prices(c, symbol="SPY", start="2024-01-01", end="2024-01-05"):
    return c.get("/api/v1/market-data/history", params={"symbol": symbol, "start_date": start, "end_date": end})


def get_fx(c, currency="USD", start="2024-01-01", end="2024-01-05"):
    return c.get("/api/v1/exchange-rates/history", params={"currency": currency, "start_date": start, "end_date": end})


def test_valid_market_data_request(make_service):
    svc, ycalls, _ = make_service(yahoo=lambda r: httpx.Response(200, json=SPY))
    with client(svc) as c:
        r = get_prices(c)
    assert r.status_code == 200
    b = r.json()
    assert b["symbol"] == "SPY" and b["provider"] == "yahoo_finance"
    assert b["asset"]["asset_class"] == "equity_etf"
    assert b["requested_range"] == {"start_date": "2024-01-01", "end_date": "2024-01-05"}
    assert b["actual_range"] == {"start_date": "2024-01-02", "end_date": "2024-01-03"}
    assert b["observation_count"] == 2 and b["data_status"] == "complete"
    assert b["observations"][0]["adjusted_close"] == 462.1
    assert b["cache"]["hit"] is False


def test_second_request_is_served_from_cache(make_service):
    svc, ycalls, _ = make_service(yahoo=lambda r: httpx.Response(200, json=SPY))
    with client(svc) as c:
        get_prices(c)
        r = get_prices(c)
        get_prices(c, end="2024-01-04")
    assert r.json()["cache"]["hit"] is True
    assert len(ycalls.requests) == 2  # different range = separate entry


def test_valid_exchange_rate_request(make_service):
    rows = [nbu_row("01.01.2024", 38.002), nbu_row("02.01.2024", 38.0144)]
    svc, _, _ = make_service(nbu=lambda r: httpx.Response(200, json=rows))
    with client(svc) as c:
        r = get_fx(c, currency="usd")
    assert r.status_code == 200
    b = r.json()
    assert b["currency"] == "USD" and b["base_currency"] == "UAH" and b["source"] == "nbu"
    assert b["observation_count"] == 2
    assert b["observations"][1] | {"retrieved_at": None} == {
        "date": "2024-01-02", "currency_code": "USD", "rate": 38.0144, "source": "nbu", "retrieved_at": None
    }


def test_invalid_date_range(make_service):
    svc, ycalls, _ = make_service()
    with client(svc) as c:
        r1 = get_prices(c, start="2024-02-01", end="2024-01-01")
        r2 = get_prices(c, start="2024-13-01")
        r3 = get_prices(c, start="2024-01-01", end="2025-06-01")  # after TODAY
        r4 = get_fx(c, start="1990-01-01", end="2024-12-31")
    assert r1.status_code == 422 and r1.json()["error"]["code"] == "invalid_date_range"
    assert r2.status_code == 422 and r2.json()["error"]["code"] == "validation_error"
    assert r3.json()["error"]["code"] == "invalid_date_range"
    assert r4.status_code == 422 and r4.json()["error"]["code"] == "date_range_too_large"
    assert ycalls.requests == []


def test_unsupported_asset_and_currency(make_service):
    svc, ycalls, ncalls = make_service()
    with client(svc) as c:
        r1 = get_prices(c, symbol="AAPL")
        r2 = get_fx(c, currency="EUR")
    assert r1.status_code == 422 and r1.json()["error"]["code"] == "unsupported_symbol"
    assert r2.status_code == 422 and r2.json()["error"]["code"] == "unsupported_currency"
    assert ycalls.requests == [] and ncalls.requests == []


def test_empty_provider_response_is_404_not_success(make_service):
    svc, _, _ = make_service(nbu=lambda r: httpx.Response(200, json=[]))
    with client(svc) as c:
        r = get_fx(c)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "no_data"


def test_provider_failure_uses_error_envelope_and_updates_status(make_service):
    def slow(r):
        raise httpx.ReadTimeout("slow", request=r)

    svc, _, _ = make_service(yahoo=slow, nbu=lambda r: httpx.Response(200, json=[nbu_row("01.01.2024", 38.0)]))
    with client(svc) as c:
        r = get_prices(c)
        get_fx(c)
        status = c.get("/api/v1/system/status").json()
    assert r.status_code == 504
    err = r.json()["error"]
    assert set(err) == {"code", "message", "request_id", "details"} and err["code"] == "provider_timeout"
    avail = {p["id"]: p["availability"] for p in status["market_data"]["providers"]}
    assert avail == {"yahoo_finance": "unavailable", "nbu": "available"}


def test_disabled_provider_returns_503(make_service):
    svc, _, _ = make_service(market_data_provider=None)
    svc.price_provider = None
    with client(svc) as c:
        r = get_prices(c)
    assert r.status_code == 503 and r.json()["error"]["code"] == "provider_not_configured"


def test_corrupted_cache_falls_back_to_provider(make_service, tmp_path):
    svc, ycalls, _ = make_service(yahoo=lambda r: httpx.Response(200, json=SPY))
    with client(svc) as c:
        get_prices(c)
        for f in tmp_path.glob("*.json"):
            f.write_text("garbage")
        r = get_prices(c)
    assert r.status_code == 200 and r.json()["cache"]["hit"] is False
    assert len(ycalls.requests) == 2
