"""The customer corrects one part of the address on the card and types only that part."""
import pytest

from app.agent import rules
from app.agent.address import merge
from app.agent.amend import amended, leaves_a_part_open, slashed
from app.agent.types import Address

CARD = Address("Flat 508, Lotus Court, Station Road", "Canara Bank", "Pune", "411021")


@pytest.mark.parametrize("message, line1, landmark", [
    ("it is 608 not 508", "Flat 608, Lotus Court, Station Road", "Canara Bank"),
    ("508 nahi, 608 hai", "Flat 608, Lotus Court, Station Road", "Canara Bank"),
    ("508 illa 608", "Flat 608, Lotus Court, Station Road", "Canara Bank"),
    ("flat no is wrong, 608", "Flat 608, Lotus Court, Station Road", "Canara Bank"),
    ("its 508A", "Flat 508A, Lotus Court, Station Road", "Canara Bank"),
    ("508 is right but it's Temple Road, not Station Road", "Flat 508, Lotus Court, Temple Road", "Canara Bank"),
    ("building ka naam Orchid Court hai", "Flat 508, Orchid Court, Station Road", "Canara Bank"),
    ("the building name is Orchid Court", "Flat 508, Orchid Court, Station Road", "Canara Bank"),
    ("Canara Bank is closed now, write Indian Bank", "Flat 508, Lotus Court, Station Road", "Indian Bank"),
    ("608", "Flat 608, Lotus Court, Station Road", "Canara Bank"),
    ("lane 7 not Station Road", "Flat 508, Lotus Court, lane 7", "Canara Bank"),
    ("why Station Road, our house is on Temple Road", "Flat 508, Lotus Court, Temple Road", "Canara Bank")])
def test_one_part_changes_and_the_rest_stays(message, line1, landmark):
    assert amended(message, CARD) == Address(line1, landmark, "Pune", "411021")


def test_in_hindi_and_tamil_script():
    assert amended("508 नहीं 608 है", Address("फ्लैट 508, लोटस कोर्ट", "", "Pune", "411021")).line1 == "फ्लैट 608, लोटस कोर्ट"
    assert amended("508 இல்ல 608", Address("ஃபிளாட் 508, ஸ்டேஷன் ரோடு", "", "Chennai", "600020")).line1 == "ஃபிளாட் 608, ஸ்டேஷன் ரோடு"


def test_a_letter_beside_the_right_number():
    assert amended("52 D not C", Address("52 C, Canal Road", "", "Pune", "411021")).line1 == "52 D, Canal Road"


@pytest.mark.parametrize("message", [
    "is 508 the flat number?", "yes 508 is right", "call me at 508", "not on the 21st, come on the 22nd", "I will be home at 6 not 5",
    "why Station Road?", "my brother lives in Orchid Court", "yes", "508 rupees is too much"])
def test_anything_else_changes_nothing(message):
    assert amended(message, CARD) is None


def test_the_part_behind_the_slash_was_missing():
    card = Address("House 17, Canal Road", "", "Pune", "411021")
    assert slashed("ghar no 17 nahi 17/B hai", card).line1 == "House 17/B, Canal Road"
    assert slashed("17/B hai kya?", card) is None


@pytest.mark.parametrize("message, is_open", [
    ("address is fine, only the apartment name is ...", True), ("address theek hai bas building ka naam galat hai", True),
    ("address is fine", False), ("yes everything is right, but call me", False)])
def test_fine_but_for_one_part_is_no_yes(message, is_open):
    assert leaves_a_part_open(message) is is_open


def test_the_whole_address_after_a_part_of_it():
    whole = Address("B Block, Flat 31, Rose Residency", "Indian Bank", "", "411021")
    assert merge(Address("B Block, Flat 31", ""), whole).line1 == whole.line1
    old = Address("12 Lake Road, H-9, my house is H-9 Canal Street", "", "Mumbai", "400013")
    assert merge(old, Address("H-9 Canal Street", "", "", "411021")) == Address("H-9 Canal Street", "", "Pune", "411021")


@pytest.mark.parametrize("message, line1, landmark", [
    ("bhaiya dhyan dena kutta hai, flat 31 Rose Residency Canal Road 411021 aur haan cash ready rakhunga", "flat 31 Rose Residency Canal Road", ""),
    ("so sorry for the trouble but my flat is 31, Rose Residency, Canal Road 411021, thanks a lot for your patience", "Flat 31, Rose Residency, Canal Road", ""),
    ("House 8, Lane 2, Canal Point Quarters, behind Indian Bank, 411021. she will receive", "House 8, Lane 2, Canal Point Quarters", "behind Indian Bank"),
    ("Flat 31 Rose Residency, ask for Verma ji's house, 411021", "Flat 31 Rose Residency", "ask for Verma ji's house"),
    ("47 Canal Road ke paas wali gali, 411021", "47 Canal Road ke paas wali gali", ""),
    ("9 Canal Street, Adyar nu podunga", "9 Canal Street, Adyar", ""),
    ("9 Canal Street 600020, vandha call pannunga", "9 Canal Street", "")])
def test_what_people_say_around_an_address_stays_out(message, line1, landmark):
    address = rules.read(message, "address", "", 499).address
    assert (address.line1, address.landmark) == (line1, landmark)


@pytest.mark.parametrize("message", ["kal doctor ke paas jana hai", "lunch time ke baad", "சாப்பாட்டு நேரம் தாண்டி"])
def test_a_place_to_go_or_a_time_is_no_landmark(message):
    assert not rules.read(message, "when", "", 499).address.landmark
