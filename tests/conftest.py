"""Shared fixtures: a fresh database and a clock that tests can move by hand."""
from datetime import datetime, timedelta

import pytest

from app import clock, store


class FakeClock:
    """Monday 21 Dec 2026, 10:00 in India, until a test moves it. Sleeping only moves the clock."""

    def __init__(self):
        self.time = datetime(2026, 12, 21, 10, 0, tzinfo=clock.IST)
        self._start = self.time

    def now(self):
        return clock.pinned.get() or self.time

    def monotonic(self):
        return (self.time - self._start).total_seconds()

    def sleep(self, seconds):
        self.time += timedelta(seconds=seconds)


@pytest.fixture
def fake_clock(monkeypatch):
    fake = FakeClock()
    for name in ("now", "monotonic", "sleep"):
        monkeypatch.setattr(clock, name, getattr(fake, name))
    return fake


@pytest.fixture
def database(tmp_path):
    store.open_db(str(tmp_path / "test.db"))
