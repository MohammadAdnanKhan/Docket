"""One place that answers "what time is it". Everything is UTC.

Overdue, due-this-week and completed-this-week are all computed against UTC dates.
A team spread across time zones would want a company time zone setting; see docs/decisions.md.
"""

from datetime import date, datetime, timedelta, timezone


def now() -> datetime:
    return datetime.now(timezone.utc)


def today() -> date:
    return now().date()


def week_start(d: date) -> date:
    """Monday of the ISO week containing d."""
    return d - timedelta(days=d.weekday())
