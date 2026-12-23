"""The only place that reads the time, so tests can control it."""
import time
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), "IST")


def now() -> datetime:
    return datetime.now(timezone.utc)


def today() -> date:
    """Today's date in India. Servers run in UTC, couriers do not."""
    return now().astimezone(IST).date()


def monotonic() -> float:
    return time.monotonic()


def sleep(seconds: float) -> None:
    time.sleep(seconds)
