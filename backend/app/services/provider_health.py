"""In-memory record of each provider's last real request outcome (no probing)."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

Availability = Literal["unknown", "available", "unavailable"]


@dataclass
class _Record:
    availability: Availability = "unknown"
    last_checked_at: datetime | None = None


class ProviderHealth:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, _Record] = {}

    def record(self, provider_id: str, ok: bool) -> None:
        with self._lock:
            self._records[provider_id] = _Record(
                "available" if ok else "unavailable", datetime.now(timezone.utc)
            )

    def get(self, provider_id: str) -> _Record:
        with self._lock:
            return self._records.get(provider_id, _Record())
