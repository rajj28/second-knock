"""A clock that only moves when a test moves it."""
from datetime import datetime, timedelta

from app import clock

MONDAY = datetime(2026, 12, 21, 10, 0, tzinfo=clock.IST)


class FakeClock:
    """Monday 21 Dec 2026, 10:00 in India, until it is moved. Sleeping only moves the clock."""

    def __init__(self, start: datetime = MONDAY):
        self.time = self._start = start

    def now(self):
        return clock.pinned.get() or self.time

    def monotonic(self):
        return (self.time - self._start).total_seconds()

    def sleep(self, seconds):
        self.time += timedelta(seconds=seconds)
