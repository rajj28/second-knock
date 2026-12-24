"""Shared fixtures: a fresh database and a clock that tests can move by hand."""
import pytest

from app import clock, intake, store
from app.tms import client as tms
from tests.fake_clock import FakeClock
from tests.fake_tms import FakeTms


@pytest.fixture
def fake_clock(monkeypatch):
    fake = FakeClock()
    for name in ("now", "monotonic", "sleep"):
        monkeypatch.setattr(clock, name, getattr(fake, name))
    return fake


@pytest.fixture
def database(tmp_path):
    store.open_db(str(tmp_path / "test.db"), scratch=True)


@pytest.fixture
def world(fake_clock, database, monkeypatch):
    """The whole app against a TMS that lives in memory."""
    tms.reset_caches()
    intake._read_all_at.clear()
    fake = FakeTms()
    fake.clock = fake_clock
    monkeypatch.setattr(tms, "default_transport", fake.transport())
    with store.session() as db:
        db.add(store.Tenant(id="t1", api_key="key-a"))
    yield fake
    tms.reset_caches()
    intake._read_all_at.clear()
