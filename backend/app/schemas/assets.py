from typing import Literal

from pydantic import Field

from app.domain.assets import AssetClass, AssetAvailability
from app.schemas.common import SCHEMA_VERSION, ApiModel

SYMBOL_PATTERN = r"^[A-Z0-9][A-Z0-9.\-]{0,14}$"


class AssetOut(ApiModel):
    symbol: str = Field(pattern=SYMBOL_PATTERN)
    name: str
    asset_class: AssetClass
    currency: Literal["USD"]
    provider_id: str
    provider_symbol: str
    availability: AssetAvailability


class AssetCatalogResponse(ApiModel):
    schema_version: Literal["1"] = SCHEMA_VERSION
    count: int
    assets: list[AssetOut]
