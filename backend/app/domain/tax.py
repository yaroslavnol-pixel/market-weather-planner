"""Preliminary annual realized-profit estimate, not tax filing or broker accounting.
Amounts are user-supplied documented UAH amounts, not portfolio mark-to-market values.
"""
import math
from app.schemas.analysis import TaxEstimateRequest, TaxEstimateResponse

def estimate_realized_tax(request: TaxEstimateRequest) -> TaxEstimateResponse:
    profit = math.fsum(o.proceeds_uah - o.documented_cost_uah for o in request.disposals)
    taxable = max(0.0, profit)
    pit, levy = taxable * request.personal_income_rate, taxable * request.military_rate
    if not all(math.isfinite(v) for v in (profit, taxable, pit, levy, pit + levy)):
        raise ValueError("Tax amounts overflowed; use finite realistic operation values")
    return TaxEstimateResponse(
        tax_year=request.tax_year, realized_profit_uah=profit, taxable_profit_uah=taxable,
        personal_income_tax_uah=pit, military_levy_uah=levy, total_tax_uah=pit+levy,
        after_tax_realized_profit_uah=profit-pit-levy, operation_count=len(request.disposals),
        personal_income_rate=request.personal_income_rate, military_rate=request.military_rate,
        assumptions=[
            "Preliminary estimate for income received in 2025, not a tax return or legal advice.",
            "Only completed security disposals in this supplied calendar-year ledger are included; unrealized gains are excluded.",
            "Proceeds and documented acquisition costs must already be correctly translated to UAH at the applicable operation dates; this endpoint does not verify receipts or fetch operation FX.",
            "Annual net profit is floored at zero only after aggregating all supplied gains and losses. No refund or loss carry-forward is modeled.",
            "The user must include all relevant realized disposals, including actual rebalancing sales; simulation rebalances are not a legal tax exemption.",
            "No FIFO matching, dividend taxation, exemptions, foreign tax credits or crypto taxation. Cost basis for each sold quantity must be supplied without double counting.",
            "Default rates are 18% PIT and 5% military levy based on official 2025 guidance. Edited rates are user assumptions, not verified law.",
        ],
        sources=["https://tr.tax.gov.ua/media-ark/news-ark/930994.html", "https://tax.gov.ua/deklaratsiyna-kampaniya-2026/stavki-podatku-na-dohodi-fizichnih-osib-ta-viyskovogo-zboru"],
    )
