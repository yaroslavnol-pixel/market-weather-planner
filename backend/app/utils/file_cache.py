"""Tiny JSON file cache. One file per (kind, provider, key, range); safe on corruption."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("app.cache")
CACHE_FORMAT = 1


@dataclass(frozen=True)
class CacheKey:
    kind: str  # "prices" | "fx"
    provider: str
    key: str  # symbol or currency
    start: str
    end: str

    def identity(self) -> dict[str, Any]:
        return {"format": CACHE_FORMAT, "kind": self.kind, "provider": self.provider,
                "key": self.key, "start": self.start, "end": self.end}

    def filename(self) -> str:
        digest = hashlib.sha256(json.dumps(self.identity(), sort_keys=True).encode()).hexdigest()[:32]
        safe = "".join(ch if ch.isalnum() else "_" for ch in self.key)
        return f"{self.kind}_{self.provider}_{safe}_{self.start}_{self.end}_{digest}.json"


@dataclass(frozen=True)
class CacheEntry:
    cached_at: datetime
    payload: dict[str, Any]


class FileCache:
    def __init__(self, directory: Path, ttl_seconds: int, enabled: bool = True) -> None:
        self.directory = directory
        self.ttl_seconds = ttl_seconds
        self.enabled = enabled and ttl_seconds > 0

    def _path(self, key: CacheKey) -> Path:
        return self.directory / key.filename()

    def get(self, key: CacheKey, now: datetime | None = None) -> CacheEntry | None:
        if not self.enabled:
            return None
        path = self._path(key)
        if not path.exists():
            return None
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(doc, dict):
                raise ValueError("cache document is not an object")
            if doc.get("identity") != key.identity():
                raise ValueError("cache identity mismatch")
            cached_at = datetime.fromisoformat(doc["cached_at"])
            if cached_at.utcoffset() is None:
                raise ValueError("cache timestamp must be timezone-aware")
            payload = doc["payload"]
            if not isinstance(payload, dict):
                raise ValueError("payload is not an object")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Discarding invalid cache file %s: %s", path.name, exc)
            self._discard(path)
            return None
        age = ((now or datetime.now(timezone.utc)) - cached_at).total_seconds()
        if age < 0 or age > self.ttl_seconds:
            self._discard(path)
            return None
        return CacheEntry(cached_at, payload)

    def put(self, key: CacheKey, payload: dict[str, Any], now: datetime | None = None) -> datetime | None:
        if not self.enabled:
            return None
        cached_at = now or datetime.now(timezone.utc)
        doc = {"identity": key.identity(), "cached_at": cached_at.isoformat(), "payload": payload}
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.directory, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, default=str)
            os.replace(tmp, self._path(key))
        except OSError as exc:  # cache is best-effort; never fail the request
            logger.warning("Could not write cache file: %s", exc)
            return None
        return cached_at

    @staticmethod
    def _discard(path: Path) -> None:
        try:
            path.unlink()
        except OSError:
            pass
