"""The simulated customers: they use the real path from failure to booking, and only when they are switched on."""
import dataclasses
from collections import Counter

import pytest

from app import followup, intake, jobs, metrics, simulate, store
from app.agent import rules, turn
from app.store import Conversation, Message, Ndr


@pytest.fixture
def busy(world, monkeypatch):
    simulate.random.seed(1)
    settings = dataclasses.replace(intake.settings, tms_api_key="key-ours", simulate=True)
    monkeypatch.setattr(intake, "settings", settings)
    monkeypatch.setattr(simulate, "settings", settings)
    return world


def pass_time(clock, minutes: int) -> None:
    for _ in range(minutes):
        clock.sleep(60)
        intake.start_waiting()
        simulate.answer()
        followup.tick()


def test_failures_become_bookings(busy, fake_clock):
    for _ in range(40):
        simulate.new_failure()
        fake_clock.sleep(5)
    assert len(busy.ndrs) == 40
    intake.poll()
    pass_time(fake_clock, 240)
    with store.session() as db:
        chats = db.query(Conversation).all()
        assert {chat.channel for chat in chats} == {"simulated"} and len(chats) == 40
        states = Counter(chat.status for chat in chats)
        numbers = metrics.metrics(db, 7)
    assert states["waiting"] == 0, states
    assert numbers["simulated"] == 40 and numbers["rescued"] >= 10 and numbers["double_bookings"] == 0
    assert states["resolved"] >= 15 and states["desk"] >= 1


def test_they_thank_a_person_who_writes_to_them(busy, fake_clock):
    simulate.new_failure()
    intake.poll()
    intake.start_waiting()
    with store.session() as db:
        chat = db.query(Conversation).one()
    turn.to_desk(chat.id, "Asked for a person")
    with store.session() as db:
        row = db.get(Conversation, chat.id)
        row.human, row.taken_by = True, "Fatima"
    turn.desk_reply(chat.id, "The rider will call you first.")
    for _ in range(5):
        fake_clock.sleep(60)
        simulate.answer()
    with store.session() as db:
        texts = [message.text for message in db.query(Message).filter_by(sender="customer")]
    assert texts == [simulate.THANKS[chat.language]]


def test_the_same_parcel_always_says_the_same(busy):
    ndr = Ndr(awb="A1", reason="ADDRESS_ISSUE", city="Pune", preferred_language=None)
    assert simulate._lines(ndr) == simulate._lines(ndr) and "4110" in " ".join(simulate._lines(ndr))


def test_off_unless_asked_for(world):
    assert not simulate.settings.simulate and simulate.settings.channel == "web"
    simulate.new_failure()
    simulate.answer()
    assert not world.ndrs
    assert "simulated customers" in [name for name, _, _ in jobs.JOBS]


def test_a_new_installation_fills_up_quickly_and_then_slows_down(busy, fake_clock):
    for _ in range(40):
        simulate.new_failure()
        intake.poll()
        intake.start_waiting()
        fake_clock.sleep(180)
    assert 20 <= len(busy.ndrs) <= 24


def test_they_answer_which_day_after_an_address_fix(busy, fake_clock, monkeypatch):
    monkeypatch.setattr(simulate, "REASONS", {"ADDRESS_ISSUE": 1})
    for _ in range(12):
        simulate.new_failure()
        fake_clock.sleep(5)
    intake.poll()
    pass_time(fake_clock, 30)
    with store.session() as db:
        numbers = metrics.metrics(db, 7)
    assert numbers["contacted"] == 12 and 5 <= numbers["rescued"] <= 11      # most finish, a few leave it for the reminder


def test_every_answer_is_understood(fake_clock):
    for kind, wanted in ((simulate.YES, "yes"), (simulate.TOMORROW, "day")):
        for language, said in kind.items():
            reading = rules.read(said, "confirm" if wanted == "yes" else "when", language, 500)
            assert reading.reply == "yes" if wanted == "yes" else f"{reading.day} {reading.slot}" == "2026-12-22 evening", said
