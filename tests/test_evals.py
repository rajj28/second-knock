"""The scoring itself: a test that is too kind is worse than none."""
import pytest

from evals import ablation, run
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


@pytest.fixture
def world(monkeypatch):
    monkeypatch.setattr(run, "_worlds", 0)
    for name in ("now", "monotonic", "sleep"):
        monkeypatch.setattr(run.clock, name, getattr(run.clock, name))            # put back afterwards
    monkeypatch.setattr(run.tms, "default_transport", None)
    yield
    run.logging.disable(run.logging.NOTSET)


def test_every_seventh_sample_ends_right_while_the_tms_keeps_failing(world):
    results = [run.play(run.sample_on(chat, run.MONDAY), seed, faults=0.3) for seed, chat in enumerate(run.load("samples")[::7])]
    assert [result["id"] for result in results if result["wanted"] or result["unasked"] or result["twice"]] == []


def test_the_protections_are_what_stops_double_bookings(world):
    """Else the table on the desk would prove nothing."""
    chat = {**run.load("samples")[0], "customer_turns": ["tomorrow morning", "yes"], "start": run.MONDAY,
            "gold": {"action": "reattempt", "date": "2026-12-22", "slot": "morning"}}
    twice = {name: sum(ablation.play(name, chat, seed)["twice"] for seed in range(25)) for name in ablation.VARIANTS}
    as_built, no_look, no_key, neither, one_try, hope = twice.values()
    assert as_built == no_key == one_try == hope == 0 and neither > no_look > 0
    assert ablation.writer._look_first is ablation._look_first and ablation.writer._post is ablation._post


def test_first_sight_covers_every_chat_we_show():
    """The Results page adds these up, so they have to be the same chats as the sets that were unseen once."""
    chats = sum(len(run.load(f"blind/{name}")) for name in run.OPEN + run.SEALED) + sum(len(run.load(f"fresh/{name}")) for name in run.FRESH)
    assert chats == sum(total for _, total, _ in run.FIRST_SIGHT)
    history = (run.HERE / "HISTORY.md").read_text(encoding="utf-8")
    assert all(f"| {total} | {right}" in history for _, total, right in run.FIRST_SIGHT[1:]) and "| 300 | 109 (" in history
    assert all(f"**{total}** | **{right} (" in history for _, total, right in run.PLAYED_LIVE)
