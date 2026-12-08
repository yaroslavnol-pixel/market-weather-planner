"""Environment-driven settings. Values here are never returned by the API verbatim."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

APP_VERSION = "0.3.0"
API_VERSION = "v1"
API_PREFIX = f"/api/{API_VERSION}"

Environment = Literal["development", "test", "production"]
_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


class ConfigError(ValueError):
    """Raised when an environment variable has an invalid value."""


def _parse_bool(name: str, raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    value = raw.strip().lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    raise ConfigError(f"{name} must be a boolean (true/false)")


def _parse_int(name: str, raw: str | None, default: int, minimum: int, maximum: int) -> int:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ConfigError(f"{name} must be between {minimum} and {maximum}")
    return value


def _parse_float(name: str, raw: str | None, default: float, minimum: float, maximum: float) -> float:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw.strip())
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc
    if not minimum <= value <= maximum:
        raise ConfigError(f"{name} must be between {minimum} and {maximum}")
    return value


def _parse_url(name: str, raw: str | None, default: str) -> str:
    value = (raw or "").strip() or default
    if not value.startswith("https://"):
        raise ConfigError(f"{name} must be an https:// URL")
    return value.rstrip("/")


DEFAULT_CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache"
DEFAULT_YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart"
# Official NBU range endpoint (same bank.gov.ua source as statdirectory/exchange).
DEFAULT_NBU_EXCHANGE_URL = "https://bank.gov.ua/NBU_Exchange/exchange_site"
SUPPORTED_MARKET_DATA_PROVIDERS = ("yahoo_finance",)


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    source = raw if raw is not None else "http://localhost:8080"
    origins = tuple(o.strip().rstrip("/") for o in source.split(",") if o.strip())
    if "*" in origins:
        raise ConfigError("FRONTEND_ORIGINS must be an explicit allowlist, not '*'")
    return origins


def _check_production_origins(raw: str | None, origins: tuple[str, ...]) -> None:
    """Production must name its deployed frontend explicitly, over https, never localhost."""
    if raw is None or not origins:
        raise ConfigError("FRONTEND_ORIGINS must be set explicitly when APP_ENV=production")
    for origin in origins:
        if not origin.startswith("https://"):
            raise ConfigError("FRONTEND_ORIGINS must use https:// origins when APP_ENV=production")


@dataclass(frozen=True)
class Settings:
    app_env: Environment = "development"
    frontend_origins: tuple[str, ...] = ("http://localhost:8080",)
    demo_mode: bool = True
    # None disables market data (endpoint answers 503 provider_not_configured).
    market_data_provider: str | None = "yahoo_finance"
    yahoo_chart_url: str = DEFAULT_YAHOO_CHART_URL
    nbu_enabled: bool = True
    nbu_exchange_url: str = DEFAULT_NBU_EXCHANGE_URL
    provider_timeout_seconds: float = 10.0
    cache_enabled: bool = True
    cache_ttl_seconds: int = 86_400
    cache_dir: Path = field(default=DEFAULT_CACHE_DIR)
    max_history_days: int = 7_320
    # Stress test computational budget: simulations * horizon_sessions * (assets + 1) must not exceed it.
    stress_max_elements: int = 16_000_000

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if environ is None else environ
        app_env = (env.get("APP_ENV") or "development").strip().lower()
        if app_env not in ("development", "test", "production"):
            raise ConfigError("APP_ENV must be development, test or production")
        raw_provider = env.get("MARKET_DATA_PROVIDER")
        provider = "yahoo_finance" if raw_provider is None else (raw_provider.strip() or None)
        if provider is not None and provider not in SUPPORTED_MARKET_DATA_PROVIDERS:
            raise ConfigError("MARKET_DATA_PROVIDER must be yahoo_finance or empty (disabled)")
        cache_dir_raw = (env.get("CACHE_DIR") or "").strip()
        origins = _parse_origins(env.get("FRONTEND_ORIGINS"))
        if app_env == "production":
            _check_production_origins(env.get("FRONTEND_ORIGINS"), origins)
        return cls(
            app_env=app_env,  # type: ignore[arg-type]
            frontend_origins=origins,
            demo_mode=_parse_bool("DEMO_MODE", env.get("DEMO_MODE"), True),
            market_data_provider=provider,
            yahoo_chart_url=_parse_url("YAHOO_CHART_URL", env.get("YAHOO_CHART_URL"), DEFAULT_YAHOO_CHART_URL),
            nbu_enabled=_parse_bool("NBU_ENABLED", env.get("NBU_ENABLED"), True),
            nbu_exchange_url=_parse_url("NBU_EXCHANGE_URL", env.get("NBU_EXCHANGE_URL"), DEFAULT_NBU_EXCHANGE_URL),
            provider_timeout_seconds=_parse_float(
                "PROVIDER_TIMEOUT_SECONDS", env.get("PROVIDER_TIMEOUT_SECONDS"), 10.0, 1.0, 60.0
            ),
            cache_enabled=_parse_bool("CACHE_ENABLED", env.get("CACHE_ENABLED"), True),
            cache_ttl_seconds=_parse_int("CACHE_TTL_SECONDS", env.get("CACHE_TTL_SECONDS"), 86_400, 0, 31_536_000),
            cache_dir=Path(cache_dir_raw) if cache_dir_raw else DEFAULT_CACHE_DIR,
            max_history_days=_parse_int("MAX_HISTORY_DAYS", env.get("MAX_HISTORY_DAYS"), 7_320, 1, 36_600),
            stress_max_elements=_parse_int(
                "STRESS_MAX_ELEMENTS", env.get("STRESS_MAX_ELEMENTS"), 16_000_000, 1, 1_000_000_000
            ),
        )
