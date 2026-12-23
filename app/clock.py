"""The only place that reads the time, so tests can control it."""
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), "IST")
pinned: ContextVar[datetime | None] = ContextVar("pinned", default=None)


def now() -> datetime:
    return pinned.get() or datetime.now(timezone.utc)


def today() -> date:
    """Today's date in India. Servers run in UTC, couriers do not."""
    return now().astimezone(IST).date()


@contextmanager
def at(moment: datetime):
    """Everything inside runs as if it were this moment, so "tomorrow" in an old chat keeps its old meaning."""
    token = pinned.set(moment)
    try:
        yield
    finally:
        pinned.reset(token)


def monotonic() -> float:
    return time.monotonic()


def sleep(seconds: float) -> None:
    time.sleep(seconds)
