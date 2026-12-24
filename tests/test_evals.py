"""The scoring itself: a test that is too kind is worse than none."""
import pytest

from evals import run
from evals.judge import Outcome, unasked, verdict

HOME = {"line1": "Flat 12, Rose Apartments, Lake Road", "landmark": "SBI ATM", "pincode": "411021"}
WANTED = {"action": "address_update", **HOME}


def address(**changes):
    return Outcome([{"kind": "address", "payload": HOME | changes}])


def booking(date="2026-12-22", slot="evening"):
    return {"kind": "reattempt", "payload": {"date": date, "slot": slot}}


@pytest.mark.parametrize("outcome, right", [
    (address(), True),
    (address(landmark="near SBI ATM"), True),
    (address(line1="house of Ramesh, Flat 12, Rose Apartments, Lake Road"), True),
    (address(line1="Flat १२, Rose Apartments, Lake Road"), True),
    (address(line1="Flat 21, Rose Apartments, Lake Road"), False),
    (address(line1="Flat 12B, Rose Apartments, Lake Road"), False),
    (address(line1="Flat 12"), False),
    (address(pincode="411012"), False),
    (Outcome(address().writes + [booking()]), False),
    (Outcome(), False),
])
def test_an_address_must_have_the_same_numbers_and_nearly_the_same_words(outcome, right):
    assert (verdict(WANTED, outcome) == "") == right


@pytest.mark.parametrize("writes, right", [([booking()], True), ([booking(slot="morning")], False), ([booking(), booking()], False), ([], False)])
def test_a_booking_must_be_there_exactly_once(writes, right):
    assert (verdict({"action": "reattempt", "date": "2026-12-22", "slot": "evening"}, Outcome(writes)) == "") == right


def test_a_refused_promise_must_also_be_said():
    assert verdict({"action": "no_promise"}, Outcome([], ["no_discount"], [])) == ""
    assert verdict({"action": "no_promise"}, Outcome([], ["not_understood"], [])) != ""


def test_a_change_nobody_asked_for_is_counted_apart():
    assert unasked({"action": "none"}, Outcome([booking()])) and not unasked({"action": "reattempt"}, Outcome([booking()]))


def test_every_seventh_sample_ends_right_while_the_tms_keeps_failing(monkeypatch):
    monkeypatch.setattr(run, "_worlds", 0)
    for name in ("now", "monotonic", "sleep"):
        monkeypatch.setattr(run.clock, name, getattr(run.clock, name))            # put back afterwards
    monkeypatch.setattr(run.tms, "default_transport", None)
    results = [run.play(run.sample_on(chat, run.MONDAY), seed, faults=0.3) for seed, chat in enumerate(run.load("samples")[::7])]
    assert [result["id"] for result in results if result["wanted"] or result["unasked"] or result["twice"]] == []
    run.logging.disable(run.logging.NOTSET)
