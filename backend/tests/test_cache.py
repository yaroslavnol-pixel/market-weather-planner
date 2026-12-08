from datetime import datetime, timedelta, timezone

from app.utils.file_cache import CacheKey, FileCache

K = CacheKey("prices", "yahoo_finance", "SPY", "2024-01-01", "2024-01-31")


def test_miss_then_hit(tmp_path):
    c = FileCache(tmp_path, 60)
    assert c.get(K) is None
    c.put(K, {"x": 1})
    entry = c.get(K)
    assert entry is not None and entry.payload == {"x": 1}


def test_expired_entry_is_a_miss_and_removed(tmp_path):
    c = FileCache(tmp_path, 60)
    old = datetime.now(timezone.utc) - timedelta(seconds=120)
    c.put(K, {"x": 1}, now=old)
    assert c.get(K) is None
    assert list(tmp_path.glob("*.json")) == []


def test_corrupted_file_is_discarded_without_crashing(tmp_path):
    c = FileCache(tmp_path, 60)
    c.put(K, {"x": 1})
    path = next(tmp_path.glob("*.json"))
    path.write_text("{not json")
    assert c.get(K) is None
    assert not path.exists()


def test_separate_entries_per_symbol_range_and_provider(tmp_path):
    c = FileCache(tmp_path, 60)
    keys = [
        K,
        CacheKey("prices", "yahoo_finance", "QQQ", "2024-01-01", "2024-01-31"),
        CacheKey("prices", "yahoo_finance", "SPY", "2024-01-01", "2024-02-29"),
        CacheKey("prices", "other", "SPY", "2024-01-01", "2024-01-31"),
        CacheKey("fx", "nbu", "SPY", "2024-01-01", "2024-01-31"),
    ]
    for i, k in enumerate(keys):
        c.put(k, {"i": i})
    assert [c.get(k).payload["i"] for k in keys] == list(range(len(keys)))
    assert len(list(tmp_path.glob("*.json"))) == len(keys)


def test_identity_mismatch_is_rejected(tmp_path):
    c = FileCache(tmp_path, 60)
    c.put(K, {"x": 1})
    path = next(tmp_path.glob("*.json"))
    path.write_text(path.read_text().replace('"SPY"', '"QQQ"'))
    assert c.get(K) is None


def test_disabled_cache_never_stores(tmp_path):
    c = FileCache(tmp_path, 60, enabled=False)
    c.put(K, {"x": 1})
    assert c.get(K) is None and list(tmp_path.iterdir()) == []
