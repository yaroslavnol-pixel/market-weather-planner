import pytest
from app.schemas.analysis import ScenarioRequest
from tests.test_backtest_api import api, BODY

def test_scenario_changes_assets_and_fx_once(api):
    c,_,_=api()
    r=c.post('/api/v1/portfolio/scenario',json={"portfolio":BODY,"shocks":[{"symbol":"SPY","price_change":-0.2}],"exchange_rate_change":0.1})
    assert r.status_code == 200, r.text
    b=r.json()
    assert b['baseline_value_usd'] == pytest.approx(2110)
    assert b['shocked_value_usd'] == pytest.approx(1055*0.8+1055)
    assert b['shocked_value_uah'] == pytest.approx(1899*42*1.1)
    assert b['change_uah'] == pytest.approx(-0.01)

def test_zero_shocks_preserve_the_backtest_value(api):
    c,_,_=api()
    b=c.post('/api/v1/portfolio/scenario',json={"portfolio":BODY,"shocks":[]}).json()
    assert b['change_usd'] == 0
    assert b['change_uah'] == 0

@pytest.mark.parametrize('shocks',[[{"symbol":"SPY","price_change":-1.1}],[{"symbol":"QQQ","price_change":0.1}],[{"symbol":"SPY","price_change":0.1}]*2])
def test_invalid_shocks_rejected(shocks):
    with pytest.raises(ValueError): ScenarioRequest.model_validate({"portfolio":BODY,"shocks":shocks})
