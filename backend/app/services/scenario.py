"""Instant hypothetical shock to backend-derived post-close holdings; no invented market prices."""
import math
from app.schemas.analysis import ScenarioRequest, ScenarioResponse
from app.services.backtest import BacktestService

def analyze_scenario(request: ScenarioRequest, backtest: BacktestService) -> ScenarioResponse:
    baseline = backtest.run(request.portfolio)
    changes = {s.symbol: s.price_change for s in request.shocks}
    value_usd = math.fsum(a.ending_value_usd * (1 + changes.get(a.symbol, 0)) for a in baseline.contributions)
    fx = baseline.time_series[-1].exchange_rate
    shocked_fx = fx * (1 + request.exchange_rate_change)
    value_uah = value_usd * shocked_fx
    if not all(math.isfinite(v) for v in (value_usd, value_uah, shocked_fx)):
        raise ValueError("Scenario values overflowed")
    return ScenarioResponse(
        baseline_date=baseline.metadata.effective_range.end_date,
        baseline_value_usd=baseline.summary.final_value_usd, baseline_value_uah=baseline.summary.final_value_uah,
        shocked_value_usd=value_usd, shocked_value_uah=value_uah,
        change_usd=value_usd/baseline.summary.final_value_usd-1,
        change_uah=value_uah/baseline.summary.final_value_uah-1,
        baseline_exchange_rate=fx, shocked_exchange_rate=shocked_fx,
        assumptions=["Hypothetical instantaneous shocks, not historical observations or predictions.", "Uses post-close ending holdings from a fresh backtest response.", "No intervening trading, rebalancing, transaction costs or taxation.", "FX shock applies once to the shocked USD value."],
        source_warnings=[w.message for w in baseline.warnings],
    )
