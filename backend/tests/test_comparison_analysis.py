import pytest
from app.services.comparison import compare_strategies
from app.schemas.portfolio import BacktestRequest
from app.services.backtest import BacktestService
from tests.test_backtest_api import BODY, SPY_ROWS, BTC_ROWS, NBU_ROWS, yahoo_handler, nbu_handler, api

def test_comparison_uses_one_price_and_fx_snapshot(make_service):
    market, yc, nc = make_service(yahoo=yahoo_handler({"SPY":SPY_ROWS,"BTC-USD":BTC_ROWS}),nbu=nbu_handler(NBU_ROWS),cache_enabled=False)
    a=BacktestRequest.model_validate({**BODY,"allocations":[{"symbol":"SPY","weight":1}]})
    b=BacktestRequest.model_validate(BODY)
    results=compare_strategies([a,b],BacktestService(market))
    assert len(yc.requests) == 2
    assert len(nc.requests) == 1
    assert results[0].summary.final_value_usd == pytest.approx(2420)
    assert results[1].summary.final_value_usd == pytest.approx(2110)
    assert [p.date for p in results[0].time_series] == [p.date for p in results[1].time_series]
    assert results[0].metadata.calculated_at == results[1].metadata.calculated_at

@pytest.mark.parametrize('change',[{"initial_capital_uah":81000},{"start_date":"2024-01-31"},{"end_date":"2024-02-01"}])
def test_comparison_rejects_inconsistent_conditions_before_market_requests(make_service,change):
    market,yc,nc=make_service()
    with pytest.raises(Exception,match='identical'):
        compare_strategies([BacktestRequest.model_validate(BODY),BacktestRequest.model_validate({**BODY,**change})],BacktestService(market))
    assert not yc.requests and not nc.requests

def test_comparison_endpoint_returns_all_strategies(api):
    c,_,_=api()
    r=c.post('/api/v1/portfolio/compare',json={"portfolios":[BODY,{**BODY,"allocations":[{"symbol":"SPY","weight":1}]}]})
    assert r.status_code == 200,r.text
    assert len(r.json()) == 2
