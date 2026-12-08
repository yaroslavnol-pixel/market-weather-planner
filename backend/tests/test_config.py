import pytest

from app.core.config import ConfigError, Settings


def test_defaults_are_safe():
    s = Settings.from_env({})
    assert s.app_env == "development"
    assert s.frontend_origins == ("http://localhost:8080",)
    assert s.demo_mode is True
    assert s.market_data_provider == "yahoo_finance"
    assert s.nbu_enabled is True
    assert s.nbu_exchange_url.startswith("https://bank.gov.ua/")
    assert s.cache_enabled is True and s.cache_ttl_seconds == 86_400
    assert s.provider_timeout_seconds == 10.0
    assert s.max_history_days == 7_320


def test_parses_environment():
    s = Settings.from_env({
        "APP_ENV": "production",
        "FRONTEND_ORIGINS": "https://a.example/, https://b.example",
        "DEMO_MODE": "false",
        "MARKET_DATA_PROVIDER": "",
        "NBU_ENABLED": "false",
        "CACHE_ENABLED": "0",
        "CACHE_TTL_SECONDS": "60",
        "PROVIDER_TIMEOUT_SECONDS": "5",
        "MAX_HISTORY_DAYS": "365",
        "CACHE_DIR": "/tmp/x",
    })
    assert s.app_env == "production"
    assert s.frontend_origins == ("https://a.example", "https://b.example")
    assert s.demo_mode is False
    assert s.market_data_provider is None
    assert s.nbu_enabled is False and s.cache_enabled is False
    assert s.cache_ttl_seconds == 60 and s.provider_timeout_seconds == 5.0
    assert s.max_history_days == 365 and str(s.cache_dir) == "/tmp/x"


def test_rejects_invalid_provider_settings():
    for env in (
        {"MARKET_DATA_PROVIDER": "alphavantage"},
        {"NBU_EXCHANGE_URL": "http://insecure.example"},
        {"PROVIDER_TIMEOUT_SECONDS": "0"},
        {"MAX_HISTORY_DAYS": "abc"},
    ):
        with pytest.raises(ConfigError):
            Settings.from_env(env)


def test_rejects_wildcard_origin():
    with pytest.raises(ConfigError):
        Settings.from_env({"FRONTEND_ORIGINS": "*"})


def test_rejects_invalid_boolean_and_environment():
    with pytest.raises(ConfigError):
        Settings.from_env({"DEMO_MODE": "maybe"})
    with pytest.raises(ConfigError):
        Settings.from_env({"APP_ENV": "staging"})


def test_production_requires_explicit_origins():
    with pytest.raises(ConfigError):
        Settings.from_env({"APP_ENV": "production"})
    with pytest.raises(ConfigError):
        Settings.from_env({"APP_ENV": "production", "FRONTEND_ORIGINS": ""})


def test_production_rejects_non_https_origins():
    with pytest.raises(ConfigError):
        Settings.from_env({"APP_ENV": "production", "FRONTEND_ORIGINS": "http://localhost:8080"})


def test_production_accepts_https_origins():
    s = Settings.from_env({"APP_ENV": "production", "FRONTEND_ORIGINS": "https://app.example"})
    assert s.frontend_origins == ("https://app.example",)
