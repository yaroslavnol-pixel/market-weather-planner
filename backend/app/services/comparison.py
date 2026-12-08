"""Compare strategies against one in-memory market snapshot and one clock/calendar.
A common asset union ensures all strategies use identical aligned sessions and factors.
"""
from app.core.errors import ValidationAppError
from app.schemas.portfolio import AllocationIn, BacktestRequest, BacktestResponse
from app.services.backtest import BacktestService, validate_configuration

class SnapshotMarket:
    def __init__(self, source):
        self.source = source
        self.settings = source.settings
        self._today = source.today()
        self.responses = {}
    def today(self):
        return self._today
    def price_history(self, symbol, start, end):
        key = ("prices", symbol, start, end)
        if key not in self.responses:
            self.responses[key] = self.source.price_history(symbol, start, end)
        return self.responses[key]
    def exchange_rate_history(self, currency, start, end):
        key = ("fx", currency, start, end)
        if key not in self.responses:
            self.responses[key] = self.source.exchange_rate_history(currency, start, end)
        return self.responses[key]

def compare_strategies(portfolios: list[BacktestRequest], backtest: BacktestService) -> list[BacktestResponse]:
    if not 2 <= len(portfolios) <= 4:
        raise ValidationAppError("invalid_comparison", "Compare between two and four strategies")
    first = portfolios[0]
    condition = lambda p: (p.initial_capital_uah, p.start_date, p.end_date, p.base_currency, p.rebalancing_frequency)
    for p in portfolios:
        validate_configuration(p, backtest.policy)
        if condition(p) != condition(first):
            raise ValidationAppError("inconsistent_conditions", "Strategies must use identical capital, dates, currency and rebalancing")
    symbols = sorted({a.symbol for p in portfolios for a in p.allocations})
    clock = backtest._now()
    snapshot = BacktestService(SnapshotMarket(backtest.market), backtest.calendar, backtest.policy, now=lambda: clock)
    output = []
    for p in portfolios:
        weights = {a.symbol: a.weight for a in p.allocations}
        common = p.model_copy(update={"allocations": [AllocationIn(symbol=s, weight=weights.get(s, 0)) for s in symbols]})
        output.append(snapshot.run(common))
    return output
