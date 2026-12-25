"""Wishes that come at an awkward moment: "if you don't come there, send it back", another rider, a new day after the booking."""
from datetime import date

import pytest

from app.agent import decide
from app.agent.rules import read
from app.agent.types import Address, Parcel, State

HOME = Address("12 Lake Road", "", "Mumbai", "400013")
PARCEL = Parcel(reason="ADDRESS_ISSUE", cod_amount=799, address=HOME)


def served(pincode):
    return pincode != "744101"


def turns(*messages, state=None):
    out = None
    for message in messages:
        state = out.state if out else state or State()
        out = decide.decide(state, read(message, state.asked, "", 799), PARCEL, served)
    return out


@pytest.mark.parametrize("message", [
    "744101 is the only pincode I have, if you dont come there send it back",
    "if you can't deliver there, cancel it",
    "if not possible then return",
    "744101 hi hai, waha nahi aate to wapas bhej do",
    "अगर वहां नहीं आ सकते तो कैंसल कर दो",
    "அங்க வர முடியலன்னா திருப்பி அனுப்புங்க",
    "anga vara mudiyalana thiruppi anuppunga",
])
def test_send_it_back_if_you_do_not_come_there(fake_clock, message):
    out = turns("my pincode is 744101", message)
    assert out.state.asked == "return" and out.writes == []         # asked once more, because it can't be undone


@pytest.mark.parametrize("message", [
    "411014, if you cant come there send it back",
    "mera pincode 411014 hai, waha nahi aa sakte to cancel kar do",
])
def test_a_pincode_we_do_serve_settles_the_condition(fake_clock, message):
    out = turns("my pincode is 744101", message)
    assert out.state.pincode == "411014" and out.state.asked != "return"


@pytest.mark.parametrize("message", ["744101 hi mera hai, please cancel mat karo", "dont send it back, my pincode is 744101"])
def test_a_refused_return_at_the_pincode_is_no_return(fake_clock, message):
    assert turns("my pincode is 744101", message).state.asked != "return"


@pytest.mark.parametrize("message", ["address badlo", "pata badaliye", "एड्रेस बदलो", "sirf address badlo"])
def test_change_the_address(fake_clock, message):
    out = turns("tomorrow evening", message)
    assert out.state.asked == "address" and out.writes == []


@pytest.mark.parametrize("message", [
    "send another rider", "can the rider be changed?", "not the same delivery boy please", "dusra delivery boy bhejo",
    "दूसरा राइडर भेजो", "vera aal anuppunga", "வேற ஆள் அனுப்புங்க",
])
def test_another_rider_is_not_promised(fake_clock, message):
    out = turns("tomorrow evening", message)
    assert ("answer_other_rider", {}) in out.say and out.writes == []


@pytest.mark.parametrize("message", ["another person will take it", "dusra aadmi le lega"])
def test_another_person_at_home_is_no_other_rider(message):
    assert read(message, "when", "", 799).question != "other_rider"


def test_a_new_day_after_the_booking_is_repeated_for_the_desk(fake_clock):
    booked = State(booked={"date": "2026-12-22", "slot": "evening"}, asked="")
    out = turns("thursday afternoon instead", state=booked)
    assert out.status == "desk" and "2026-12-24 afternoon" in out.desk_reason and out.writes == []
    key, values = out.say[-1]
    assert key == "change_noted" and values["wish"] == {"date": date(2026, 12, 24).isoformat(), "slot": "afternoon"}


def test_a_day_that_does_not_suit_after_the_booking_is_no_wish_for_it(fake_clock):
    booked = State(booked={"date": "2026-12-22", "slot": "evening"}, asked="")
    out = turns("not tuesday", state=booked)
    assert out.status == "desk" and out.say[-1][0] == "change_booked"


NEW_ADDRESS = {"line1": "Flat 12, Rose Apartments", "landmark": "City Mall", "city": "Pune", "pincode": "411021"}
VISIT = {"day": "2026-12-23", "slot": "morning"}


def on_the_card(message, **known):
    state = State(asked="confirm", **known)
    state.proposal = decide._proposal(state, PARCEL)
    out = turns(message, state=state)
    return out, [change["kind"] for change in out.writes]


@pytest.mark.parametrize("message", [
    "yes, just change the address", "yes update the address only", "yes change the address, delivery later", "right, change the address, no visit for now",
    "haan sahi hai, bas address badlo, delivery ka time mat rakhna", "haan address change kar do, delivery baad me", "haan address hi badlo",
    "ha address badal do, din baad me bataunga", "हां, सिर्फ पता बदल दो", "ठीक है, पता बदल दीजिए, दिन बाद में बताऊंगा",
    "ஆமா அட்ரஸ் மட்டும் மாத்துங்க", "ஆமாம் சரிதான், அட்ரஸ் அப்டேட் பண்ணுங்க, நாள் அப்புறம் சொல்றேன்", "aama address change pannunga, naal apuram solren",
])
def test_yes_only_the_address_books_no_visit(fake_clock, message):
    assert on_the_card(message, **NEW_ADDRESS, **VISIT)[1] == ["address"]
    assert on_the_card(message, **NEW_ADDRESS)[1] == ["address"]


@pytest.mark.parametrize("message", ["yes change the address", "yes please update my address", "haan address badlo", "हां पता बदल दो", "aama address maathunga"])
def test_yes_change_the_address_means_the_one_we_showed(fake_clock, message):
    assert on_the_card(message, **NEW_ADDRESS, **VISIT)[1] == ["address", "reattempt"]


@pytest.mark.parametrize("message", ["yes but change the address", "yes but the address is wrong", "haan lekin address change karna hai", "correct the address",
                                     "address badlo", "sirf address badlo", "dont change the address", "can you change the address?"])
def test_the_new_address_is_not_saved_without_a_clear_yes(fake_clock, message):
    assert on_the_card(message, **NEW_ADDRESS, **VISIT)[1] == []


def test_change_the_address_without_a_yes_keeps_what_they_typed(fake_clock):
    out, _ = on_the_card("sirf address badlo", **NEW_ADDRESS, **VISIT)
    assert out.state.line1 == NEW_ADDRESS["line1"] and [change["kind"] for change in out.state.proposal] == ["address"]


@pytest.mark.parametrize("message", ["yes make it prepaid, delivery later", "haan online payment kar do, delivery abhi mat karna", "हां प्रीपेड कर दो, दिन बाद में बताऊंगा"])
def test_yes_to_the_payment_with_the_visit_later(fake_clock, message):
    assert on_the_card(message, prepaid=True, **VISIT)[1] == ["prepaid"]


def test_delivery_baad_me_is_no_complaint():
    assert "upset" not in read("delivery baad me", "confirm", "", 799).asks and "upset" in read("delivery bad service", "confirm", "", 799).asks


def test_the_day_they_asked_for_stays_in_the_note(fake_clock):
    booked = State(booked={"date": "2026-12-22", "slot": "evening"}, asked="")
    out = turns("thursday evening instead", "dont send the rider on tuesday please", state=booked)
    assert "2026-12-24 evening" in out.desk_reason
