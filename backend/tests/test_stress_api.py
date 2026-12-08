"""POST /api/v1/portfolio/stress-test with mocked Yahoo and NBU transports (no network).

Synthetic history: real XNYS sessions from 2023-06-01 to 2024-12-27 (SPY), BTC daily candles for
every calendar day, NBU rates on weekdays. `conftest.TODAY` is 2024-12-31.
"""

from __future__ import annotations

from datetime import date, timedelta

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domain.calendar import XnysCalendar
from app.domain.monte_carlo import estimate_statistics, log_returns
from app.main import create_app
from app.services.stress_test import StressTestService
from tests.test_backtest_api import nbu_handler, yahoo_handler

URL = "/api/v1/portfolio/stress-test"
START, LAST_PRICE_DAY = date(2023, 6, 1), date(2024, 12, 27)
SESSIONS = XnysCalendar().sessions(START, LAST_PRICE_DAY)
T0 = SESSIONS[-1]


def _history() -> tuple[dict[date, float], dict[date, float], dict[date, float]]:
    rng = np.random.default_rng(2024)
    spy = dict(zip(SESSIONS, (400.0 * np.exp(np.cumsum(rng.normal(0.0005, 0.010, len(SESSIONS))))).tolist()))
    days = [START - timedelta(days=5) + timedelta(days=i) for i in range((LAST_PRICE_DAY - START).days + 6)]
    btc = dict(zip(days, (30_000.0 * np.exp(np.cumsum(rng.normal(0.001, 0.030, len(days))))).tolist()))
    weekdays = [d for d in days if d.weekday() < 5]
    nbu = dict(zip(weekdays, (36.5 * np.exp(np.cumsum(rng.normal(0.0003, 0.002, len(weekdays))))).tolist()))
    return spy, btc, nbu


SPY, BTC, NBU = _history()
BODY = {
    "allocations": [{"symbol": "SPY", "weight": 0.6}, {"symbol": "BTC-USD", "weight": 0.4}],
    "initial_capital_uah": 1_000_000,
    "estimation_start": "2023-06-01",
    "estimation_end": "2024-12-31",
    "simulations": 400,
    "horizon_sessions": 63,
    "confidence": 0.95,
    "seed": 42,
}


@pytest.fixture
def api(make_service):
    def _api(spy=None, btc=None, nbu=None, yahoo=None, nbu_transport=None, **settings):
        settings.setdefault("cache_ttl", 0)  # no cache: every call in a test sees its own mock data
        svc, ycalls, ncalls = make_service(
            yahoo=yahoo or yahoo_handler({"SPY": SPY if spy is None else spy, "BTC-USD": BTC if btc is None else btc}),
            nbu=nbu_transport or nbu_handler(NBU if nbu is None else nbu),
            **settings,
        )
        app = create_app(Settings(), market_data=svc, stress_test=StressTestService(svc))
        return TestClient(app, raise_server_exceptions=False), ycalls, ncalls
    return _api


def post(client: TestClient, **overrides):
    body = {**BODY, **overrides}
    return client.post(URL, json={k: v for k, v in body.items() if v is not None})


# ----- successful calculation -----------------------------------------------------------------

def test_full_calculation_returns_the_documented_schema(api):
    client, ycalls, ncalls = api()
    r = post(client)
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {
        "schema_version", "metadata", "coverage", "model", "results", "warnings", "data_sources", "methodology",
    }
    m = body["metadata"]
    assert m["model_version"] == "stress-1.0" and m["seed"] == 42 and m["seed_generated"] is False
    assert (m["simulations"], m["horizon_sessions"], m["confidence"]) == (400, 63, 0.95)
    assert m["requested_estimation_range"] == {"start_date": "2023-06-01", "end_date": "2024-12-31"}
    assert m["estimation_range"] == {"start_date": "2023-06-01", "end_date": T0.isoformat()}
    assert m["starting_session"] == T0.isoformat() == "2024-12-27"
    assert m["observation_count"] == len(SESSIONS) - 1
    rate = m["initial_exchange_rate"]
    assert rate == {"rate": NBU[T0], "rate_date": T0.isoformat(), "valuation_date": T0.isoformat(), "source": "nbu"}
    assert m["initial_capital_uah"] == 1_000_000
    assert m["initial_capital_usd"] == pytest.approx(1_000_000 / NBU[T0], rel=1e-15)
    assert m["allocations"] == [{"symbol": "SPY", "weight": 0.6}, {"symbol": "BTC-USD", "weight": 0.4}]
    assert m["rebalancing"]["frequency"] == "monthly" and m["rebalancing"]["commission_rate"] == 0.0
    assert m["rebalancing_count"] == 4  # first sessions of Jan, Feb, Mar and Apr 2025 (63rd session = 1 Apr)
    assert (m["price_provider"], m["exchange_rate_provider"]) == ("yahoo_finance", "nbu")
    assert m["limits"] == {
        "max_simulations": 10_000, "max_horizon_sessions": 2_520, "min_observations": 252,
        "max_elements": 16_000_000, "requested_elements": 400 * 63 * 3,
    }

    results = body["results"]
    paths = results["percentile_paths"]
    assert len(paths["dates"]) == 64 and paths["dates"][0] == "2024-12-27" and paths["dates"][1] == "2024-12-30"
    assert [s["percentile"] for s in paths["series"]] == [5.0, 25.0, 50.0, 75.0, 95.0]
    for s in paths["series"]:
        assert len(s["usd"]) == len(s["uah"]) == 64
        assert s["usd"][0] == m["initial_capital_usd"] and s["uah"][0] == pytest.approx(1_000_000, abs=1e-6)
    for cur in ("usd", "uah"):
        final = {p["percentile"]: p["value"] for p in results[f"final_value_{cur}"]["percentiles"]}
        for s in paths["series"]:  # percentile paths end at the final distribution
            assert s[cur][-1] == final[s["percentile"]]
        dist, loss, risk = results[f"final_value_{cur}"], results[f"loss_{cur}"], results[f"tail_risk_{cur}"]
        assert dist["count"] == loss["count"] == 400 and sum(dist["histogram"]["counts"]) == 400
        assert dist["minimum"] <= dist["mean"] <= dist["maximum"] and dist["std"] > 0
        assert 0.0 <= loss["probability_of_loss"] <= 1.0
        assert risk["currency"] == cur.upper() and risk["confidence"] == 0.95
        assert risk["cvar"] >= risk["var"] and risk["tail_count"] == 20
        assert risk["var_return"] == pytest.approx(risk["var"] / risk["initial_value"])
        # VaR is the 95% loss quantile = initial - 5% value quantile.
        assert risk["var"] == pytest.approx(risk["initial_value"] - final[5.0], rel=1e-12)
        assert {p["percentile"]: p["value"] for p in loss["percentiles"]}[95.0] == pytest.approx(risk["var"])
    for scope in ("average", "tail"):
        a = results[f"attribution_{scope}"]
        assert a["total_pnl_uah"] == pytest.approx(
            a["price_contribution_uah"] + a["fx_contribution_uah"] + a["interaction_contribution_uah"]
        )
    avg, tail = results["attribution_average"], results["attribution_tail"]
    assert (avg["scope"], avg["simulation_count"]) == ("all_simulations", 400)
    assert avg["total_pnl_uah"] == pytest.approx(results["final_value_uah"]["mean"] - 1_000_000, abs=1e-6)
    assert (tail["scope"], tail["simulation_count"]) == ("uah_tail", results["tail_risk_uah"]["tail_count"])
    assert tail["total_pnl_uah"] == pytest.approx(-results["tail_risk_uah"]["cvar"], abs=1e-6)

    codes = {n["code"] for n in body["methodology"]["limitations"]}
    assert codes >= {"not_a_forecast", "normal_distribution", "volatile_assets", "crisis_correlations",
                     "stationarity", "nbu_reference_rate"}
    kinds = [(s["kind"], s["symbol"], s["provider"], s["price_basis"]) for s in body["data_sources"]]
    assert kinds[:2] == [("prices", "SPY", "yahoo_finance", "adjusted_close"),
                         ("prices", "BTC-USD", "yahoo_finance", "close")]
    assert ("exchange_rate", "USD/UAH", "nbu", "official_rate") in kinds
    assert len(ycalls.requests) == 2 and len(ncalls.requests) >= 1

    def keys(node):
        if isinstance(node, dict):
            for k, v in node.items():
                yield k
                yield from keys(v)
        elif isinstance(node, list):
            for v in node:
                yield from keys(v)

    # This phase has no tax, demo, shock or scenario fields anywhere in the response.
    assert not [k for k in keys(body) if any(x in k for x in ("tax", "demo", "shock", "scenario"))]


def test_model_statistics_are_computed_from_the_mocked_history(api):
    """Recompute the factor statistics by hand from the mock data with the documented alignment."""
    body = post(api()[0]).json()
    spy = np.array([SPY[s] for s in SESSIONS])
    btc = np.array([BTC[s - timedelta(days=1)] for s in SESSIONS])  # previous completed UTC candle
    fx = np.array([NBU[max(d for d in NBU if d <= s)] for s in SESSIONS])  # latest rate on or before
    stats = estimate_statistics(log_returns(np.column_stack([spy, btc, fx])), 252)
    model = body["model"]
    assert model["factors"] == ["SPY", "BTC-USD", "USD/UAH"]
    assert model["mean_daily_log_return"] == pytest.approx(stats.mean.tolist(), rel=1e-9)
    assert model["daily_volatility"] == pytest.approx(stats.volatility.tolist(), rel=1e-9)
    assert np.array(model["correlation"]) == pytest.approx(stats.correlation, abs=1e-9)
    assert model["covariance_correction"] is None
    # A real calculation: outcomes vary and the rate contributes to UAH results.
    assert body["results"]["final_value_usd"]["std"] > 0
    assert body["results"]["attribution_average"]["fx_contribution_uah"] != 0


def test_same_seed_reproduces_and_another_seed_differs(api):
    client, _, _ = api()
    a, b, c = post(client).json(), post(client).json(), post(client, seed=43).json()
    assert a["results"] == b["results"]
    assert a["results"]["tail_risk_uah"] != c["results"]["tail_risk_uah"]
    assert a["model"] == c["model"]  # the same history gives the same statistics


def test_missing_seed_is_generated_and_returned(api):
    client, _, _ = api()
    first = post(client, seed=None).json()
    m = first["metadata"]
    assert m["seed_generated"] is True and 0 <= m["seed"] <= 2_147_483_647
    again = post(client, seed=m["seed"]).json()
    assert again["results"] == first["results"] and again["metadata"]["seed_generated"] is False


def test_defaults_and_default_five_year_window(api):
    client, _, _ = api()
    r = client.post(URL, json={"allocations": BODY["allocations"], "initial_capital_uah": 250_000})
    assert r.status_code == 200, r.text
    body = r.json()
    m = body["metadata"]
    assert (m["simulations"], m["horizon_sessions"], m["confidence"]) == (1_000, 252, 0.95)
    # Requested: five years to "today"; actual dates come from the data that exists.
    assert m["requested_estimation_range"] == {"start_date": "2019-12-31", "end_date": "2024-12-31"}
    assert m["estimation_range"] == {"start_date": "2023-06-01", "end_date": "2024-12-27"}
    cov = body["coverage"]
    assert cov["common_sessions"] == len(SESSIONS) and cov["excluded_sessions"] > 800
    assert cov["return_observations"] == m["observation_count"] == len(SESSIONS) - 1
    assert any(w["code"] == "sessions_excluded" for w in body["warnings"])
    assert len(body["results"]["percentile_paths"]["dates"]) == 253
    assert body["results"]["tail_risk_uah"]["tail_count"] == 50


# ----- data quality ---------------------------------------------------------------------------

def test_coverage_is_reported_per_factor_and_gaps_are_not_filled(api):
    gap = SESSIONS[100:103]  # three consecutive SPY sessions without data
    lone = SESSIONS[200]
    spy = {d: v for d, v in SPY.items() if d not in gap}
    btc = {d: v for d, v in BTC.items() if d != lone - timedelta(days=1)}
    body = post(api(spy=spy, btc=btc)[0]).json()
    cov = body["coverage"]
    by = {f["factor"]: f for f in cov["factors"]}
    # 2024-12-30 and 12-31 are completed sessions without SPY data -> also excluded.
    assert cov["candidate_sessions"] == len(SESSIONS) + 2
    assert by["SPY"]["missing_count"] == 5 and by["SPY"]["missing_dates"][:3] == [d.isoformat() for d in gap]
    assert by["SPY"]["last_available_session"] == "2024-12-27"
    assert by["BTC-USD"]["missing_count"] == 3 and by["BTC-USD"]["missing_dates"][0] == lone.isoformat()
    assert by["USD/UAH"]["missing_count"] == 0 and by["USD/UAH"]["coverage_ratio"] == 1.0
    assert by["USD/UAH"]["carried_forward_sessions"] >= 1
    assert by["SPY"]["coverage_ratio"] == pytest.approx(1 - 5 / cov["candidate_sessions"])
    assert cov["common_sessions"] == len(SESSIONS) - 4 and cov["excluded_sessions"] == 6
    # A 3-session gap removes 4 returns, a single missing session removes 2: none spans a gap.
    assert cov["return_observations"] == body["metadata"]["observation_count"] == len(SESSIONS) - 1 - 6
    warning = next(w for w in body["warnings"] if w["code"] == "sessions_excluded")
    assert gap[0].isoformat() in warning["dates"] and lone.isoformat() in warning["dates"]
    assert body["metadata"]["starting_session"] == "2024-12-27"

    # The statistics equal a hand calculation on the remaining consecutive pairs only.
    keep = [s for s in SESSIONS if s not in gap and s != lone]
    index = {s: i for i, s in enumerate(SESSIONS)}
    consecutive = np.array([index[b] - index[a] == 1 for a, b in zip(keep, keep[1:])])
    levels = np.column_stack([
        [SPY[s] for s in keep], [BTC[s - timedelta(days=1)] for s in keep],
        [NBU[max(d for d in NBU if d <= s)] for s in keep],
    ])
    stats = estimate_statistics(log_returns(levels, consecutive), 252)
    assert np.array(body["model"]["correlation"]) == pytest.approx(stats.correlation, abs=1e-9)
    assert np.isfinite(np.array(body["model"]["correlation"])).all()


def test_exchange_rate_is_selected_without_look_ahead(api):
    """No NBU rate on the starting session: the earlier rate is used, never a later one."""
    nbu = {d: v for d, v in NBU.items() if d != T0}
    nbu[date(2024, 12, 30)] = 9_999.0  # published after t0; must never value t0
    body = post(api(nbu=nbu)[0]).json()
    rate = body["metadata"]["initial_exchange_rate"]
    assert rate["rate_date"] == "2024-12-26" and rate["rate"] == NBU[date(2024, 12, 26)]
    assert rate["rate_date"] <= body["metadata"]["starting_session"] == "2024-12-27"
    assert body["metadata"]["initial_capital_usd"] == pytest.approx(1_000_000 / NBU[date(2024, 12, 26)])
    assert max(s["uah"][0] for s in body["results"]["percentile_paths"]["series"]) < 1_000_001


def test_future_crypto_candle_is_never_used(api):
    btc = {**BTC, T0: 9_999_999.0}  # the candle dated t0 closes after the NYSE close
    a, b = post(api()[0]).json(), post(api(btc=btc)[0]).json()
    assert a["model"] == b["model"] and a["results"] == b["results"]


def test_insufficient_observations_is_an_explicit_error(api):
    r = post(api()[0], estimation_start="2024-06-03")
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "insufficient_history" and err["details"]["minimum_observations"] == 252
    spy = {d: v for d, v in SPY.items() if d >= date(2024, 3, 1)}  # window is long, data is short
    r = post(api(spy=spy)[0])
    err = r.json()["error"]
    assert r.status_code == 422 and err["code"] == "insufficient_history"
    assert err["details"]["observations"] < 252
    spy_cov = next(c for c in err["details"]["coverage"] if c["factor"] == "SPY")
    assert spy_cov["missing_count"] > 150 and "filled" in err["message"]


def test_constant_exchange_rate_is_rejected_not_given_zero_correlation(api):
    r = post(api(nbu={d: 36.5686 for d in NBU})[0])
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "zero_variance_factor" and err["details"] == {"factors": ["USD/UAH"]}


def test_missing_asset_and_missing_fx_data(api):
    r = post(api(yahoo=yahoo_handler({"SPY": SPY}))[0])
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_market_data"
    assert r.json()["error"]["details"]["missing"][0]["symbol"] == "BTC-USD"
    # Only one old rate exists: it is the latest rate on or before every session (existing alignment
    # rule), so the factor never changes -> explicit error instead of invented correlations.
    r = post(api(nbu={date(2010, 1, 1): 8.0})[0])
    assert r.status_code == 422 and r.json()["error"]["code"] == "zero_variance_factor"
    # Rates start in the middle of the window: sessions before the first rate have no rate at all.
    late = {d: v for d, v in NBU.items() if d >= date(2024, 6, 3)}
    r = post(api(nbu=late)[0])
    err = r.json()["error"]
    assert r.status_code == 422 and err["code"] == "insufficient_history"
    fx_cov = next(c for c in err["details"]["coverage"] if c["factor"] == "USD/UAH")
    assert fx_cov["missing_count"] > 200 and fx_cov["missing_dates"][0] == "2023-06-01"
    r = post(api(nbu_transport=lambda request: httpx.Response(200, json=[]))[0])
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_exchange_rate"


def test_provider_failures_are_not_hidden(api):
    r = post(api(yahoo=lambda request: httpx.Response(500))[0])
    assert r.status_code == 502 and r.json()["error"]["code"].startswith("provider")
    r = post(api(nbu_transport=lambda request: httpx.Response(503))[0])
    assert r.status_code == 502

    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    r = post(api(yahoo=timeout)[0])
    assert r.status_code == 504 and r.json()["error"]["code"] == "provider_timeout"
    for response in (r,):
        assert "results" not in response.json() and response.json()["error"]["request_id"]


# ----- validation and limits ------------------------------------------------------------------

@pytest.mark.parametrize("overrides, code", [
    ({"allocations": [{"symbol": "SPY", "weight": 0.6}, {"symbol": "BTC-USD", "weight": 0.5}]}, "invalid_allocation"),
    ({"allocations": [{"symbol": "SPY", "weight": 1.2}, {"symbol": "BTC-USD", "weight": -0.2}]}, "invalid_allocation"),
    ({"allocations": [{"symbol": "SPY", "weight": 0.5}, {"symbol": "SPY", "weight": 0.5}]}, "invalid_allocation"),
    ({"allocations": [{"symbol": "AAPL", "weight": 1.0}]}, "unsupported_symbol"),
    ({"estimation_start": "2024-12-01", "estimation_end": "2024-06-01"}, "invalid_date_range"),
    ({"estimation_end": "2025-01-15"}, "invalid_date_range"),
    ({"estimation_start": "1990-01-01"}, "date_range_too_large"),
    ({"allocations": []}, "validation_error"),
    ({"initial_capital_uah": 0}, "validation_error"),
    ({"simulations": 0}, "validation_error"),
    ({"horizon_sessions": 0}, "validation_error"),
    ({"confidence": 1.0}, "validation_error"),
    ({"confidence": 0}, "validation_error"),
    ({"seed": -1}, "validation_error"),
    ({"seed": 1.5}, "validation_error"),
    ({"tax_rate": 0.23}, "validation_error"),  # no tax parameters in this phase
])
def test_invalid_requests(api, overrides, code):
    client, ycalls, ncalls = api()
    r = post(client, **overrides)
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == code
    assert not ycalls.requests and not ncalls.requests  # rejected before any provider call


@pytest.mark.parametrize("overrides, limit, requested, maximum", [
    ({"simulations": 10_001, "horizon_sessions": 21}, "max_simulations", 10_001, 10_000),
    ({"simulations": 100, "horizon_sessions": 2_521}, "max_horizon_sessions", 2_521, 2_520),
    ({"simulations": 10_000, "horizon_sessions": 2_520}, "max_elements", 10_000 * 2_520 * 3, 16_000_000),
])
def test_limits_return_422_and_are_never_reduced_silently(api, overrides, limit, requested, maximum):
    client, ycalls, _ = api()
    r = post(client, **overrides)
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "stress_limit_exceeded" and "request_id" in err
    violation = next(v for v in err["details"]["violations"] if v["limit"] == limit)
    assert (violation["requested"], violation["maximum"]) == (requested, maximum)
    assert not ycalls.requests


def test_element_budget_is_configurable(api):
    client, _, _ = api(stress_max_elements=400 * 63 * 3)
    assert post(client).status_code == 200  # exactly at the budget
    r = post(client, simulations=401)
    assert r.status_code == 422 and r.json()["error"]["code"] == "stress_limit_exceeded"
    violation = r.json()["error"]["details"]["violations"][0]
    assert violation == {
        "limit": "max_elements", "requested": 401 * 63 * 3, "maximum": 400 * 63 * 3,
        "formula": "simulations * horizon_sessions * (assets + 1)",
        "simulations": 401, "horizon_sessions": 63, "factors": 3,
    }
    assert Settings.from_env({"STRESS_MAX_ELEMENTS": "5000000"}).stress_max_elements == 5_000_000
    assert Settings.from_env({}).stress_max_elements == 16_000_000


def test_few_simulations_warning_and_single_asset(api):
    client, _, _ = api()
    body = post(client, allocations=[{"symbol": "SPY", "weight": 1.0}], simulations=200).json()
    assert body["model"]["factors"] == ["SPY", "USD/UAH"]
    assert any(w["code"] == "few_simulations" for w in body["warnings"])
    assert body["metadata"]["limits"]["requested_elements"] == 200 * 63 * 2


def test_backtest_endpoint_is_unchanged_by_the_stress_service(api):
    client, _, _ = api()
    r = client.post("/api/v1/portfolio/backtest", json={
        "initial_capital_uah": 80_000, "start_date": "2024-01-30", "end_date": "2024-02-02",
        "allocations": [{"symbol": "SPY", "weight": 1.0}],
    })
    assert r.status_code == 200 and "risk" in r.json() and "results" not in r.json()


# ----- audit regressions ----------------------------------------------------------------------

def test_collinear_assets_trigger_a_reported_covariance_correction(api):
    """QQQ = 0.8 * SPY: identical log returns, so the covariance matrix is singular."""
    qqq = {d: v * 0.8 for d, v in SPY.items()}
    client, _, _ = api(yahoo=yahoo_handler({"SPY": SPY, "QQQ": qqq}))
    r = post(client, allocations=[{"symbol": "SPY", "weight": 0.5}, {"symbol": "QQQ", "weight": 0.5}])
    assert r.status_code == 200, r.text
    body = r.json()
    correction = body["model"]["covariance_correction"]
    assert correction is not None
    assert correction["min_eigenvalue_original"] < correction["eigenvalue_floor"] <= correction["max_eigenvalue"]
    assert correction["min_eigenvalue_corrected"] > 0 and correction["correction_norm"] > 0
    warning = next(w for w in body["warnings"] if w["code"] == "covariance_corrected")
    assert warning["details"] == {
        "min_eigenvalue_original": correction["min_eigenvalue_original"],
        "min_eigenvalue_corrected": correction["min_eigenvalue_corrected"],
        "correction_norm": correction["correction_norm"],
    }
    # Reported statistics are the uncorrected estimates; results stay finite.
    assert body["model"]["correlation"][0][1] == pytest.approx(1.0, abs=1e-9)
    assert body["model"]["daily_volatility"][0] == pytest.approx(body["model"]["daily_volatility"][1], rel=1e-9)
    assert body["results"]["tail_risk_uah"]["cvar"] >= body["results"]["tail_risk_uah"]["var"]


def test_small_tail_sample_is_reported(api):
    client, _, _ = api()
    body = post(client, simulations=1_000, confidence=0.999).json()
    for cur in ("usd", "uah"):
        risk = body["results"][f"tail_risk_{cur}"]
        assert risk["tail_count"] == 1
        assert risk["cvar"] == body["results"][f"loss_{cur}"]["maximum"] >= risk["var"]  # the single worst loss
    warned = {w["symbol"]: w for w in body["warnings"] if w["code"] == "small_tail_sample"}
    assert set(warned) == {"USD", "UAH"}
    assert warned["UAH"]["details"] == {"tail_count": 1.0, "minimum_tail_observations": 20.0}
    assert not [w for w in post(client).json()["warnings"] if w["code"] == "small_tail_sample"]  # 20 in the tail


def test_requested_simulation_count_is_never_altered(api):
    client, _, _ = api()
    for simulations in (1, 333, 1_001):
        results = post(client, simulations=simulations, horizon_sessions=21).json()["results"]
        for key in ("final_value_usd", "final_value_uah", "loss_usd", "loss_uah"):
            assert results[key]["count"] == simulations == sum(results[key]["histogram"]["counts"])
        assert results["attribution_average"]["simulation_count"] == simulations


def test_stress_test_without_a_configured_provider_is_503():
    app = create_app(Settings(market_data_provider=None))
    r = TestClient(app, raise_server_exceptions=False).post(URL, json=BODY)
    assert r.status_code == 503 and r.json()["error"]["code"] == "provider_not_configured"
