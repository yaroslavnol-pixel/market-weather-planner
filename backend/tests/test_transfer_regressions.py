"""Regression cases discovered during archive audit; no live network."""
import json
from datetime import date
import httpx
import pytest
from app.utils.file_cache import CacheKey, FileCache
from tests.test_backtest_api import api, post
from tests.test_market_data_api import SPY

def test_non_object_cache_is_a_miss(tmp_path):
    cache = FileCache(tmp_path, 60)
    key = CacheKey("prices", "yahoo_finance", "SPY", "2024-01-01", "2024-01-05")
    cache.put(key, {"x": 1})
    path = next(tmp_path.glob("*.json"))
    path.write_text("[]")
    assert cache.get(key) is None

def test_naive_cache_timestamp_is_a_miss(tmp_path):
    cache = FileCache(tmp_path, 60)
    key = CacheKey("prices", "yahoo_finance", "SPY", "2024-01-01", "2024-01-05")
    cache.put(key, {"x": 1})
    path = next(tmp_path.glob("*.json"))
    doc = json.loads(path.read_text())
    doc["cached_at"] = "2024-01-01T12:00:00"
    path.write_text(json.dumps(doc))
    assert cache.get(key) is None

@pytest.mark.parametrize("kind", ["prices", "fx"])
def test_empty_cached_history_refetches(make_service, tmp_path, kind):
    from tests.conftest import nbu_row
    svc, ycalls, ncalls = make_service(yahoo=lambda r: httpx.Response(200, json=SPY), nbu=lambda r: httpx.Response(200, json=[nbu_row("02.01.2024", 40)]))
    lo, hi = date(2024,1,1), date(2024,1,5)
    fetch = (lambda: svc.price_history("SPY", lo, hi)) if kind == "prices" else (lambda: svc.exchange_rate_history("USD", lo, hi))
    fetch()
    path = next(tmp_path.glob("*.json"))
    doc = json.loads(path.read_text());doc["payload"]["observations"] = []
    path.write_text(json.dumps(doc))
    response = fetch()
    assert response.observation_count > 0
    assert len(ycalls.requests if kind == "prices" else ncalls.requests) == 2

def test_current_day_prices_are_never_reused_from_cache(make_service):
    from tests.conftest import ts, yahoo_payload
    svc, calls, _ = make_service(yahoo=lambda r: httpx.Response(200, json=yahoo_payload([ts(2024,12,31)], [100], [100], [100], [100])))
    lo=hi=date(2024,12,31)
    assert svc.price_history("SPY",lo,hi).cache.hit is False
    assert svc.price_history("SPY",lo,hi).cache.hit is False
    assert len(calls.requests) == 2

def test_final_rebalance_weights_match_post_close_asset_values(api):
    client, _, _ = api()
    response=post(client,end_date="2024-02-01")
    assert response.status_code == 200
    data=response.json()
    for asset in data["contributions"]:
        assert asset["ending_weight"] == pytest.approx(0.5)
        assert asset["ending_weight"] == pytest.approx(asset["ending_value_usd"] / data["summary"]["final_value_usd"])
