"""NYSE (XNYS) trading-session calendar. Sessions come from exchange_calendars, never from weekdays."""

from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache
from typing import Protocol

# First session the calendar must cover (SPY began trading in January 1993).
CALENDAR_START = "1993-01-01"


class TradingCalendar(Protocol):
    name: str

    def sessions(self, start: date, end: date) -> list[date]:
        """Actual trading sessions with start <= session <= end, ascending."""
        ...

    def session_close(self, session: date) -> datetime:
        """Timezone-aware (UTC) closing time of a session, early closes included."""
        ...


@lru_cache(maxsize=1)
def _xnys():  # type: ignore[no-untyped-def]
    import exchange_calendars as xcals

    return xcals.get_calendar("XNYS", start=CALENDAR_START)


class XnysCalendar:
    name = "XNYS"

    def bounds(self) -> tuple[date, date]:
        cal = _xnys()
        return cal.first_session.date(), cal.last_session.date()

    def sessions(self, start: date, end: date) -> list[date]:
        first, last = self.bounds()
        lo, hi = max(start, first), min(end, last)
        if lo > hi:
            return []
        return [ts.date() for ts in _xnys().sessions_in_range(lo.isoformat(), hi.isoformat())]

    def session_close(self, session: date) -> datetime:
        return _xnys().session_close(session.isoformat()).to_pydatetime()


def first_sessions_of_months(calendar: TradingCalendar, start: date, end: date) -> list[date]:
    """First actual trading session of every calendar month that falls within [start, end].

    Derived from the full calendar month, not from the first session at or after `start`.
    """
    sessions = calendar.sessions(start.replace(day=1), end)
    firsts: list[date] = []
    seen: set[tuple[int, int]] = set()
    for s in sessions:
        key = (s.year, s.month)
        if key not in seen:
            seen.add(key)
            if start <= s <= end:
                firsts.append(s)
    return firsts
