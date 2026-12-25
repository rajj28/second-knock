""""Yes, but …": a yes with a new wish in it is no yes to the card as it stands."""
import pytest

from app.agent import decide, rules
from app.agent.types import Address, Parcel, State

SAVED = Address("12 Lake Road", "", "Mumbai", "400013")


def on_the_card(message: str, **parcel):
    parcel = Parcel(reason="CUSTOMER_NOT_REACHABLE", cod_amount=799, address=SAVED, **parcel)
    shown = decide.decide(State(), rules.read("tomorrow evening", "when", "", 799), parcel, lambda pincode: True).state
    assert [change["kind"] for change in shown.proposal] == ["reattempt"]
    return decide.decide(shown, rules.read(message, "confirm", "", 799), parcel, lambda pincode: True)


@pytest.mark.parametrize("message", [
    "yes but i dont have cash", "yes i will pay online", "haan par online pay karunga", "haan par cash nahi hai", "हां पर कैश नहीं है",
    "हां पर ऑनलाइन दूंगा", "ஆமா ஆனா கேஷ் இல்ல", "aama aana cash illa"])
def test_the_payment_is_shown_before_the_visit_is_booked(message):
    """The visit was booked and the wish to pay online was lost."""
    after = on_the_card(message)
    assert not after.writes and [change["kind"] for change in after.state.proposal] == ["prepaid", "reattempt"]


def test_who_pays_online_already_can_simply_say_so():
    assert [change["kind"] for change in on_the_card("yes i will pay online", pays_online=True).writes] == ["reattempt"]


@pytest.mark.parametrize("message", [
    "yes but the address is old", "that is my old address", "haan par address purana hai", "address purana hai", "हां पर पता पुराना है", "ஆமா ஆனா அட்ரஸ் பழசு",
    "aama aana address pazhasu"])
def test_an_old_address_is_asked_for_again(message):
    after = on_the_card(message)
    assert not after.writes and after.state.asked == "address"


@pytest.mark.parametrize("message", ["yes, old address is fine", "haan purana address hi sahi hai"])
def test_unless_the_old_one_is_right(message):
    assert on_the_card(message).state.asked == "confirm"


@pytest.mark.parametrize("message", ["yes except the time", "yes, except for the day", "haan par kisi aur time", "हां पर किसी और समय", "ஆமா டைம் தவிர"])
def test_everything_but_the_time(message):
    assert not on_the_card(message).writes


@pytest.mark.parametrize("message", ["yes but call me before coming", "haan par call karke aana", "yes but cash only", "yes, i have the cash ready", "haan cash ready hai"])
def test_a_wish_that_fits_the_card_is_a_yes(message):
    after = on_the_card(message)
    assert after.writes or after.state.proposal and after.state.asked == "confirm"
