"""Whatever day we offer, the customer can answer with it. Each day and time of day we write is sent back to us
in the ways people shorten it, on every day of the week and at different hours, in all four languages."""
from datetime import datetime, timedelta

import pytest

from app import clock
from app.agent import decide, rules, texts
from app.agent.calendar import delivery_days, open_slots
from app.agent.types import Parcel, State

PARCEL = Parcel(reason="CUSTOMER_NOT_REACHABLE")
MONDAY = datetime(2026, 12, 21, tzinfo=clock.IST)


def _proposed(message: str, language: str) -> tuple:
    """The day and slot we would show after this answer to "We can come on Monday 21, Tuesday 22 or ..."."""
    state = State(asked="when", last=[["later_ok", {}]])
    out = decide.decide(state, rules.read(message, "when", language, 0), PARCEL, lambda pincode: True)
    shown = [change["payload"] for change in out.state.proposal if change["kind"] == "reattempt"]
    return (shown[0]["date"], shown[0]["slot"]) if shown and out.state.asked == "confirm" else ("", out.say)


@pytest.mark.parametrize("language", ["en", "hinglish", "hi", "ta"])
@pytest.mark.parametrize("ahead", range(7))
@pytest.mark.parametrize("hour", [8, 10, 13, 20])
def test_a_day_we_offer_can_be_sent_back(fake_clock, language, ahead, hour):
    fake_clock.time = MONDAY + timedelta(days=ahead, hours=hour)
    wrong = []
    for day in delivery_days():
        name = texts.weekday(day, language)
        for answer in (name, f"{name} {day.day}", f"{day.day}", f"{day.day} {name}", texts.day_text(day, language)):
            got = _proposed(answer, language)
            if got[0] != day.isoformat():
                wrong.append((answer, got))
            for slot in open_slots(day):
                said = f"{answer} {texts.SLOTS[language][slot]}"
                if _proposed(said, language) != (day.isoformat(), slot):
                    wrong.append((said, _proposed(said, language)))
    assert not wrong, f"{len(wrong)} of the answers to our own offer were misread: {wrong[:6]}"
