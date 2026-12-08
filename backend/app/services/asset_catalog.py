from __future__ import annotations

from app.core.errors import NotFoundError
from app.domain.assets import ASSET_CATALOG, Asset
from app.schemas.assets import AssetCatalogResponse, AssetOut

__all__ = ["ASSET_CATALOG", "find_asset", "get_asset", "list_assets", "to_out"]


def to_out(asset: Asset) -> AssetOut:
    return AssetOut(
        symbol=asset.symbol,
        name=asset.name,
        asset_class=asset.asset_class,
        currency=asset.currency,
        provider_id=asset.provider_id,
        provider_symbol=asset.provider_symbol,
        availability=asset.availability,
    )


def list_assets(catalog: tuple[Asset, ...] = ASSET_CATALOG) -> AssetCatalogResponse:
    items = [to_out(a) for a in catalog]
    return AssetCatalogResponse(count=len(items), assets=items)


def find_asset(symbol: str, catalog: tuple[Asset, ...] = ASSET_CATALOG) -> Asset | None:
    return next((a for a in catalog if a.symbol == symbol), None)


def get_asset(symbol: str, catalog: tuple[Asset, ...] = ASSET_CATALOG) -> AssetOut:
    asset = find_asset(symbol, catalog)
    if asset is not None:
        return to_out(asset)
    raise NotFoundError(f"Asset '{symbol}' is not in the catalog", {"symbol": symbol})
