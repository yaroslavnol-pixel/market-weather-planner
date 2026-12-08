from typing import Literal

from app.schemas.common import SCHEMA_VERSION, ApiModel


class HealthResponse(ApiModel):
    schema_version: Literal["1"] = SCHEMA_VERSION
    status: Literal["ok"] = "ok"
    backend: Literal["available"] = "available"
    api_version: str
    app_version: str
    stage: Literal["foundation"] = "foundation"
    # Kept unchanged for the frontend health contract. Implemented services (backtesting, Monte
    # Carlo, VaR / CVaR) are listed by GET /system/status; tax is not implemented.
    financial_engine: Literal["historical_backtesting"] = "historical_backtesting"
