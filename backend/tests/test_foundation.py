from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import create_app
from app.policy import DEFAULT_POLICY, NBU_EXCHANGE_URL


def test_tax_default_is_23_percent():
    assert DEFAULT_POLICY.hypothetical_tax_rate == Decimal("0.23")


def test_tax_basis_is_positive_uah_appreciation():
    assert DEFAULT_POLICY.taxable_basis == "positive_uah_appreciation"


def test_tax_is_not_deducted_from_holdings():
    assert DEFAULT_POLICY.deduct_tax_from_holdings is False


def test_rebalancing_is_monthly():
    assert DEFAULT_POLICY.rebalance_frequency == "monthly"


def test_risk_confidence_is_95_percent():
    assert DEFAULT_POLICY.confidence_level == Decimal("0.95")


def test_official_nbu_exchange_source():
    assert DEFAULT_POLICY.exchange_rate_source == "NBU"
    assert NBU_EXCHANGE_URL == "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange"


def test_fx_is_a_distinct_correlated_factor():
    assert DEFAULT_POLICY.exchange_rate_as_correlated_factor is True


def test_historical_model_prevents_look_ahead():
    assert DEFAULT_POLICY.prevent_look_ahead is True


def test_live_valuation_does_not_rerun_backtest():
    assert DEFAULT_POLICY.live_valuation_reruns_backtest is False


def test_live_valuation_does_not_rerun_monte_carlo():
    assert DEFAULT_POLICY.live_valuation_reruns_monte_carlo is False


def test_missing_data_is_identified():
    assert DEFAULT_POLICY.identify_missing_data is True


def test_stale_quotes_are_identified():
    assert DEFAULT_POLICY.identify_stale_quotes is True


def test_fabricated_results_are_disallowed():
    assert DEFAULT_POLICY.allow_fabricated_market_results is False


def test_supported_assets():
    assert DEFAULT_POLICY.supported_assets == ("SPY", "QQQ", "GLD", "TLT", "BTC-USD")


def test_usd_and_uah_currencies():
    assert DEFAULT_POLICY.base_currency == "USD"
    assert DEFAULT_POLICY.domestic_currency == "UAH"


def test_future_simulation_parameters_are_preserved():
    assert DEFAULT_POLICY.forecast_horizon_trading_days == 252
    assert DEFAULT_POLICY.monte_carlo_simulations == 1000
    assert DEFAULT_POLICY.correlation_method == "cholesky"


def test_rebalancing_timing_and_no_commissions():
    assert DEFAULT_POLICY.rebalance_timing == "close_of_first_nyse_trading_day"
    assert DEFAULT_POLICY.transaction_commission_rate == Decimal("0")
    assert DEFAULT_POLICY.capital_input_currency == "UAH"


def test_only_approved_endpoints_exist():
    with TestClient(create_app()) as client:
        paths = client.get("/openapi.json").json()["paths"]
        assert set(paths) == {
            "/api/v1/health", "/api/v1/system/status", "/api/v1/assets", "/api/v1/assets/{symbol}",
            "/api/v1/market-data/history", "/api/v1/exchange-rates/history",
            "/api/v1/portfolio/backtest",
            "/api/v1/portfolio/stress-test",
            "/api/v1/portfolio/compare",
            "/api/v1/portfolio/tax-estimate",
            "/api/v1/portfolio/scenario",
        }
        # Only POST is exposed on the stress-test path.
        assert set(paths["/api/v1/portfolio/stress-test"]) == {"post"}
        # New analysis endpoints are additive; all existing paths remain unchanged.
        for path in ("/api/v1/portfolio/compare", "/api/v1/portfolio/tax-estimate", "/api/v1/portfolio/scenario"):
            assert set(paths[path]) == {"post"}
