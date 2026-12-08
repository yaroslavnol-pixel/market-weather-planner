"""Time-series hygiene shared by providers: sort, de-duplicate, reject invalid rows.

Never creates observations: missing days stay missing, invalid rows are dropped and reported.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from typing import TypeVar

from app.core.errors import ProviderError
from app.schemas.market_data import QualityWarning

T = TypeVar("T")


def sort_and_deduplicate(
    rows: Sequence[T], key: Callable[[T], date], same: Callable[[T, T], bool]
) -> tuple[list[T], list[QualityWarning]]:
    """Chronological order; identical duplicates collapse with a warning; conflicting ones fail."""
    by_date: dict[date, T] = {}
    dupes: list[date] = []
    for row in rows:
        d = key(row)
        existing = by_date.get(d)
        if existing is None:
            by_date[d] = row
            continue
        if not same(existing, row):
            raise ProviderError(
                "provider_conflicting_data",
                "Provider returned conflicting observations for the same date",
                {"date": d.isoformat()},
            )
        dupes.append(d)
    warnings: list[QualityWarning] = []
    if dupes:
        warnings.append(
            QualityWarning(
                code="duplicate_date",
                message="Identical duplicate observations were collapsed",
                dates=sorted(set(dupes)),
            )
        )
    return [by_date[d] for d in sorted(by_date)], warnings


def warning_if(code: str, message: str, dates: list[date]) -> list[QualityWarning]:
    return [QualityWarning(code=code, message=message, dates=sorted(dates))] if dates else []  # type: ignore[arg-type]
