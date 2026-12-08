import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.schemas.analysis import TaxEstimateRequest
from app.domain.tax import estimate_realized_tax

BODY={"tax_year":2025,"disposals":[{"operation_id":"sale-1","symbol":"SPY","acquisition_date":"2024-01-01","disposal_date":"2025-12-01","proceeds_uah":120000,"documented_cost_uah":100000}]}

def test_tax_is_on_realized_profit_not_proceeds():
    result=estimate_realized_tax(TaxEstimateRequest.model_validate(BODY))
    assert result.taxable_profit_uah == 20000
    assert result.personal_income_tax_uah == 3600
    assert result.military_levy_uah == 1000
    assert result.total_tax_uah == 4600

def test_losses_offset_gains_before_applying_rates():
    loss={**BODY["disposals"][0],"operation_id":"sale-2","proceeds_uah":90000}
    r=estimate_realized_tax(TaxEstimateRequest.model_validate({**BODY,"disposals":[*BODY["disposals"],loss]}))
    assert r.realized_profit_uah == 10000
    assert r.total_tax_uah == 2300

def test_net_loss_has_no_tax_or_modeled_credit():
    r=estimate_realized_tax(TaxEstimateRequest.model_validate({**BODY,"disposals":[{**BODY["disposals"][0],"proceeds_uah":90000}]}))
    assert r.realized_profit_uah == -10000
    assert r.total_tax_uah == 0

def test_duplicate_disposal_is_rejected():
    with pytest.raises(ValueError): TaxEstimateRequest.model_validate({**BODY,"disposals":BODY["disposals"]*2})

def test_custom_rates_are_used_once():
    r=estimate_realized_tax(TaxEstimateRequest.model_validate({**BODY,"personal_income_rate":0.10,"military_rate":0.02}))
    assert r.total_tax_uah == 2400

@pytest.mark.parametrize("override",[{"tax_year":2026},{"disposals":[{**BODY["disposals"][0],"symbol":"BTC-USD"}]},{"disposals":[{**BODY["disposals"][0],"disposal_date":"2024-01-01"}]},{"disposals":[{**BODY["disposals"][0],"acquisition_date":"2026-01-01"}]},{"unrealized_gain":1000000}])
def test_unsupported_tax_inputs_rejected(override):
    with pytest.raises(ValueError): TaxEstimateRequest.model_validate({**BODY,**override})

def test_tax_endpoint_returns_the_estimate():
    c=TestClient(create_app())
    r=c.post('/api/v1/portfolio/tax-estimate',json=BODY)
    assert r.status_code == 200
    assert r.json()['total_tax_uah'] == 4600
