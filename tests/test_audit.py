"""Our bookings are compared with what the TMS says, and the pilot stops at a second booking even if we did not notice it."""
import pytest
from sqlalchemy import select

from app import audit, pilot, store
from app.store import TmsWrite
from tests.customer import Chat


def results() -> list:
    with store.session() as db:
        return [w.compared for w in db.scalars(select(TmsWrite).order_by(TmsWrite.id))]


@pytest.fixture
def booked(world, monkeypatch):
    monkeypatch.setattr(audit.intake, "our_tenant", lambda: "t1")
    chat = Chat(world, channel="web")
    chat.says("tomorrow evening")
    chat.says("yes")
    assert chat.booked
    return world, chat


def test_a_booking_is_compared_once_and_not_too_early(booked, fake_clock):
    assert audit.run() == 0 and results() == [None]
    fake_clock.sleep(121)
    assert audit.run() == 1 and results() == ["same"]
    assert audit.run() == 0


def test_a_second_booking_in_the_tms_stops_the_pilot(booked, fake_clock):
    tms, chat = booked
    shipment = next(iter(tms.shipments.values()))
    tms._record(shipment, "REATTEMPT_SCHEDULED", "a second one")
    fake_clock.sleep(121)
    audit.run()
    assert results() == ["double"] and pilot.paused()


def test_a_booking_changed_by_somebody_in_the_tms_is_seen_but_stops_nothing(booked, fake_clock):
    tms, chat = booked
    next(iter(tms.shipments.values()))["next_attempt"]["slot"] = "morning"
    fake_clock.sleep(121)
    audit.run()
    assert results() == ["moved"] and not pilot.paused()


def test_targets_stay_open_until_they_can_be_judged(booked):
    with store.session() as db:
        targets = {t["name"].split(",")[0]: t for t in pilot.targets(db)}
    assert targets["Return rate"]["met"] is None and targets["Re-attempt success"]["met"] is None
    cost = targets["Cost per rescued parcel"]
    assert cost["value"] > 0 and cost["met"] is None and "20 parcels" in cost["note"]
