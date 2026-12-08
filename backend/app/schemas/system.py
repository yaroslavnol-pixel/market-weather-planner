from datetime import datetime
from typing import Literal

from app.schemas.common import SCHEMA_VERSION, ApiModel, ServiceState


class ServiceStatus(ApiModel):
    id: str
    name: str
    status: ServiceState


class ProviderStatus(ApiModel):
    id: str
    name: str
    implemented: bool
    configured: bool
    # From the last real request only; "unknown" until one has been made. Never probed.
    availability: Literal["unknown", "available", "unavailable"]
    last_checked_at: datetime | None = None


class MarketDataStatus(ApiModel):
    status: ServiceState
    providers: list[ProviderStatus]


class SystemStatusResponse(ApiModel):
    schema_version: Literal["1"] = SCHEMA_VERSION
    backend: Literal["operational"] = "operational"
    api_version: str
    app_version: str
    environment: Literal["development", "test", "production"]
    demo_mode: bool
    market_data: MarketDataStatus
    services: list[ServiceStatus]
