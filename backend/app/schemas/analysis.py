"""Additive analytical endpoints; existing backtest/stress contracts remain unchanged."""
from datetime import date
from typing import Literal
from pydantic import Field, model_validator
from app.schemas.common import ApiModel
from app.schemas.portfolio import BacktestRequest

class RealizedDisposal(ApiModel):
    operation_id: str = Field(min_length=1, max_length=100)
    symbol: Literal["SPY", "QQQ", "GLD", "TLT"]
    acquisition_date: date
    disposal_date: date
    proceeds_uah: float = Field(ge=0, allow_inf_nan=False)
    documented_cost_uah: float = Field(ge=0, allow_inf_nan=False)

class TaxEstimateRequest(ApiModel):
    tax_year: Literal[2025] = 2025
    personal_income_rate: float = Field(default=0.18, ge=0, le=1, allow_inf_nan=False)
    military_rate: float = Field(default=0.05, ge=0, le=1, allow_inf_nan=False)
    disposals: list[RealizedDisposal] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def validate_operations(self):
        ids = [o.operation_id for o in self.disposals]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate operation IDs would count the same disposal twice")
        for o in self.disposals:
            if o.disposal_date.year != self.tax_year or o.acquisition_date > o.disposal_date:
                raise ValueError("Disposal must be in the selected year and not before acquisition")
        if self.personal_income_rate + self.military_rate > 1:
            raise ValueError("Combined rates must not exceed 100%")
        return self

class TaxEstimateResponse(ApiModel):
    schema_version: Literal["1"] = "1"
    model: Literal["preliminary-realized-2025"] = "preliminary-realized-2025"
    tax_year: int
    realized_profit_uah: float
    taxable_profit_uah: float
    personal_income_tax_uah: float
    military_levy_uah: float
    total_tax_uah: float
    after_tax_realized_profit_uah: float
    operation_count: int
    personal_income_rate: float
    military_rate: float
    assumptions: list[str]
    sources: list[str]

class Shock(ApiModel):
    symbol: str = Field(min_length=1, max_length=15)
    price_change: float = Field(ge=-1, le=10, allow_inf_nan=False)

class ScenarioRequest(ApiModel):
    portfolio: BacktestRequest
    shocks: list[Shock] = Field(max_length=20)
    exchange_rate_change: float = Field(gt=-1, le=10, default=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_shocks(self):
        symbols = [s.symbol for s in self.shocks]
        if len(symbols) != len(set(symbols)):
            raise ValueError("Each shock symbol must be unique")
        if any(s not in {a.symbol for a in self.portfolio.allocations} for s in symbols):
            raise ValueError("Shock symbol is not in the portfolio")
        return self

class ScenarioResponse(ApiModel):
    schema_version: Literal["1"] = "1"
    model: Literal["hypothetical-instant-shock"] = "hypothetical-instant-shock"
    baseline_date: date
    baseline_value_usd: float
    baseline_value_uah: float
    shocked_value_usd: float
    shocked_value_uah: float
    change_usd: float
    change_uah: float
    baseline_exchange_rate: float
    shocked_exchange_rate: float
    assumptions: list[str]
    source_warnings: list[str]

class ComparisonRequest(ApiModel):
    portfolios: list[BacktestRequest] = Field(min_length=2, max_length=4)
