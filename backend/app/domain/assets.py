"""Asset catalog. Adding an asset is a data change here; no engine code depends on the list."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AssetClass = Literal["equity_etf", "commodity_etf", "bond_etf", "crypto"]
# "catalog_only": listed and approved, but market data is not yet downloadable.
AssetAvailability = Literal["catalog_only", "available", "disabled"]


@dataclass(frozen=True)
class Asset:
    symbol: str
    name: str
    asset_class: AssetClass
    currency: Literal["USD"]
    provider_id: str
    provider_symbol: str
    availability: AssetAvailability = "catalog_only"


ASSET_CATALOG: tuple[Asset, ...] = (
    Asset("SPY", "SPDR S&P 500 ETF Trust", "equity_etf", "USD", "yahoo_finance", "SPY"),
    Asset("QQQ", "Invesco QQQ Trust (Nasdaq-100)", "equity_etf", "USD", "yahoo_finance", "QQQ"),
    Asset("GLD", "SPDR Gold Shares", "commodity_etf", "USD", "yahoo_finance", "GLD"),
    Asset("TLT", "iShares 20+ Year Treasury Bond ETF", "bond_etf", "USD", "yahoo_finance", "TLT"),
    Asset("BTC-USD", "Bitcoin", "crypto", "USD", "yahoo_finance", "BTC-USD"),
)
