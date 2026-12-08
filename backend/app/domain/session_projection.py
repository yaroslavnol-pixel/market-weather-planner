"""Future XNYS sessions for simulation horizons. Sessions come from exchange_calendars, never from weekdays.

The backtest calendar (app.domain.calendar.XnysCalendar) ends about one year after today, which
is shorter than the longest stress horizon. This calendar is built for the range it is asked
about, so first-session-of-month rebalancing can be scheduled on every simulated session.
Sessions after today follow the exchange's published holiday rules; closures announced later
cannot be known.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache


@lru_cache(maxsize=8)
def _xnys(start_year: int, end_year: int):  # type: ignore[no-untyped-def]
    import exchange_calendars as xcals

    return xcals.get_calendar("XNYS", start=f"{start_year}-01-01", end=f"{end_year}-12-31")


class ProjectedXnysCalendar:
    name = "XNYS"

    def sessions(self, start: date, end: date) -> list[date]:
        """Sessions with start <= session <= end, ascending."""
        if start > end:
            return []
        # Five-year buckets keep the number of distinct cached calendars small. One extra year on
        # each side keeps the requested range inside the calendar, and the range is clamped to the
        # calendar's first and last session: exchange_calendars rejects a bound outside them
        # (1 January of the first year is never a session).
        cal = _xnys(start.year - start.year % 5 - 1, end.year + (4 - end.year % 5) + 1)
        lo, hi = max(start, cal.first_session.date()), min(end, cal.last_session.date())
        if lo > hi:
            return []
        return [ts.date() for ts in cal.sessions_in_range(lo.isoformat(), hi.isoformat())]

    def next_sessions(self, after: date, count: int) -> list[date]:
        """The first `count` sessions strictly after `after`."""
        if count < 1:
            return []
        first = after + timedelta(days=1)
        span = count * 3 // 2 + 30  # calendar days; sessions are about 252 of every 365 days
        while True:
            found = self.sessions(first, first + timedelta(days=span))
            if len(found) >= count:
                return found[:count]
            span *= 2
