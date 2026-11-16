"""The days a channel publishes on (16 Nov 2026: three films a week, Monday, Wednesday and Friday, in place of one a day).
A channel that names no days publishes every day."""
from datetime import datetime, timedelta

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def allowed(when: datetime, days: tuple[str, ...]) -> bool:
    return not days or DAYS[when.weekday()] in days


def following(slot: datetime, days: tuple[str, ...]) -> datetime:
    """The next publishing day's slot after this one, at the same time of day."""
    nxt = slot + timedelta(days=1)
    while not allowed(nxt, days):
        nxt += timedelta(days=1)
    return nxt
