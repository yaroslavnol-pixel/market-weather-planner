from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def client(**overrides) -> TestClient:
    return TestClient(create_app(Settings(**overrides)), raise_server_exceptions=False)


def test_health_reports_status_version_and_availability():
    with client() as c:
        r = c.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["backend"] == "available"
    assert body["api_version"] == "v1"
    assert body["financial_engine"] == "historical_backtesting"
    assert r.headers["x-request-id"]


def test_system_status_never_reports_unimplemented_services_as_available():
    with client(demo_mode=False) as c:
        body = c.get("/api/v1/system/status").json()
    assert body["backend"] == "operational"
    assert body["demo_mode"] is False
    states = {s["id"]: s["status"] for s in body["services"]}
    assert {k for k, v in states.items() if v == "available"} == {
        "health", "asset_catalog", "market_data", "exchange_rates", "currency_conversion", "backtesting",
        "monte_carlo", "risk",  # stress testing phase 1: POST /portfolio/stress-test
    }
    for sid in ("tax", "stress_scenarios", "live_valuation"):
        assert states[sid] == "not_implemented"
    assert set(states) == {
        "health", "asset_catalog", "market_data", "exchange_rates", "currency_conversion", "backtesting",
        "monte_carlo", "risk", "tax", "stress_scenarios", "live_valuation",
    }
    # Implemented and configured, but never reported available without a real request.
    for p in body["market_data"]["providers"]:
        assert p["implemented"] is True and p["configured"] is True
        assert p["availability"] == "unknown"


def test_system_status_does_not_expose_configuration_values():
    with client(frontend_origins=("https://secret-origin.example",), market_data_provider="yahoo") as c:
        text = c.get("/api/v1/system/status").text
    assert "secret-origin" not in text
    assert "frontend_origins" not in text


def test_asset_catalog_contains_the_five_approved_assets_with_metadata():
    with client() as c:
        body = c.get("/api/v1/assets").json()
    assert body["count"] == 5
    assert [a["symbol"] for a in body["assets"]] == ["SPY", "QQQ", "GLD", "TLT", "BTC-USD"]
    for a in body["assets"]:
        assert set(a) == {
            "symbol", "name", "asset_class", "currency", "provider_id", "provider_symbol", "availability"
        }
        assert a["currency"] == "USD"
        assert a["availability"] == "catalog_only"
    classes = {a["symbol"]: a["asset_class"] for a in body["assets"]}
    assert classes == {
        "SPY": "equity_etf", "QQQ": "equity_etf", "GLD": "commodity_etf",
        "TLT": "bond_etf", "BTC-USD": "crypto",
    }


def test_single_asset_lookup():
    with client() as c:
        r = c.get("/api/v1/assets/BTC-USD")
    assert r.status_code == 200
    assert r.json()["name"] == "Bitcoin"


def test_unknown_asset_returns_404_error_envelope():
    with client() as c:
        r = c.get("/api/v1/assets/XYZ", headers={"X-Request-ID": "abc-123"})
    assert r.status_code == 404
    err = r.json()["error"]
    assert err["code"] == "not_found"
    assert err["request_id"] == "abc-123"
    assert err["details"] == {"symbol": "XYZ"}


def test_invalid_symbol_fails_pydantic_validation_with_422():
    with client() as c:
        r = c.get("/api/v1/assets/spy!")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_unknown_route_uses_error_envelope():
    with client() as c:
        r = c.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_unhandled_errors_do_not_leak_internals():
    app = create_app(Settings())

    @app.get("/boom")
    def boom():
        raise RuntimeError("database password is hunter2")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/boom")
    assert r.status_code == 500
    err = r.json()["error"]
    assert err["code"] == "internal_error"
    assert err["message"] == "Internal server error"
    assert err["details"] is None
    assert "hunter2" not in r.text


def test_cors_allows_only_configured_origins():
    with client(frontend_origins=("http://localhost:8080",)) as c:
        ok = c.get("/api/v1/health", headers={"Origin": "http://localhost:8080"})
        bad = c.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:8080"
    assert "access-control-allow-origin" not in bad.headers


def test_system_status_reports_monte_carlo_and_var_only_when_their_data_sources_are_configured():
    for overrides in ({"market_data_provider": None}, {"nbu_enabled": False}):
        with client(**overrides) as c:
            states = {s["id"]: s["status"] for s in c.get("/api/v1/system/status").json()["services"]}
        assert states["monte_carlo"] == states["risk"] == states["backtesting"] == "not_configured"
        assert states["tax"] == states["stress_scenarios"] == states["live_valuation"] == "not_implemented"
