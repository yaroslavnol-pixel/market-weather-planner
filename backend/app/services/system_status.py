from __future__ import annotations

from app.core.config import API_VERSION, APP_VERSION, Settings
from app.providers.base import PROVIDERS
from app.schemas.health import HealthResponse
from app.schemas.system import (
    MarketDataStatus,
    ProviderStatus,
    ServiceStatus,
    SystemStatusResponse,
)
from app.services.provider_health import ProviderHealth

_NOT_IMPLEMENTED: tuple[tuple[str, str], ...] = (
    ("tax", "Hypothetical tax model"),
    ("stress_scenarios", "Stress scenarios"),
    ("live_valuation", "Live valuation"),
)


def health() -> HealthResponse:
    return HealthResponse(api_version=API_VERSION, app_version=APP_VERSION)


def system_status(settings: Settings, provider_health: ProviderHealth) -> SystemStatusResponse:
    configured = {
        "yahoo_finance": settings.market_data_provider == "yahoo_finance",
        "nbu": settings.nbu_enabled,
    }
    providers = []
    for p in PROVIDERS:
        rec = provider_health.get(p.id)
        providers.append(
            ProviderStatus(
                id=p.id, name=p.name, implemented=True, configured=configured[p.id],
                availability=rec.availability, last_checked_at=rec.last_checked_at,
            )
        )
    prices_on = configured["yahoo_finance"]
    fx_on = configured["nbu"]
    services = [
        ServiceStatus(id="health", name="Health check", status="available"),
        ServiceStatus(id="asset_catalog", name="Asset catalog", status="available"),
        ServiceStatus(
            id="market_data", name="Historical market data",
            status="available" if prices_on else "not_configured",
        ),
        ServiceStatus(
            id="exchange_rates", name="NBU historical exchange rates",
            status="available" if fx_on else "not_configured",
        ),
        ServiceStatus(
            id="currency_conversion", name="UAH/USD capital conversion",
            status="available" if fx_on else "not_configured",
        ),
        ServiceStatus(
            id="backtesting", name="Historical backtesting",
            status="available" if prices_on and fx_on else "not_configured",
        ),
        # Stress testing phase 1: POST /portfolio/stress-test (needs prices and NBU rates).
        ServiceStatus(
            id="monte_carlo", name="Monte Carlo simulation",
            status="available" if prices_on and fx_on else "not_configured",
        ),
        ServiceStatus(
            id="risk", name="VaR / CVaR",
            status="available" if prices_on and fx_on else "not_configured",
        ),
        *(ServiceStatus(id=i, name=n, status="not_implemented") for i, n in _NOT_IMPLEMENTED),
    ]
    return SystemStatusResponse(
        api_version=API_VERSION,
        app_version=APP_VERSION,
        environment=settings.app_env,
        demo_mode=settings.demo_mode,
        market_data=MarketDataStatus(
            status="available" if prices_on else "not_configured", providers=providers
        ),
        services=services,
    )
