"""One name on the card is wrong and the customer types only the right one."""
import pytest

from app import safety
from app.agent import rules
from app.agent.rename import renamed
from app.agent.types import Address

CARD = Address("Flat 7, Tulip Heights, 22 Station Road, Lake View", "Water Tank", "Pune", "411021")


@pytest.mark.parametrize("message, line1, landmark", [
    ("not Station Road, it's Temple Road", "Flat 7, Tulip Heights, 22 Temple Road, Lake View", "Water Tank"),
    ("it's Jasmine Heights, not Tulip Heights", "Flat 7, Jasmine Heights, 22 Station Road, Lake View", "Water Tank"),
    ("Lake View nahi, Hill View hai", "Flat 7, Tulip Heights, 22 Station Road, Hill View", "Water Tank"),
    ("Station Road illa, Temple Road", "Flat 7, Tulip Heights, 22 Temple Road, Lake View", "Water Tank"),
    ("Water Tank galat hai, Bus Depot hai", "Flat 7, Tulip Heights, 22 Station Road, Lake View", "Bus Depot")])
def test_only_that_name_changes(message, line1, landmark):
    assert renamed(message, CARD) == Address(line1, landmark)


def test_in_hindi_and_tamil_script():
    assert renamed("स्टेशन रोड नहीं, मंदिर रोड है", Address("फ्लैट 7, 22 स्टेशन रोड", "")).line1 == "फ्लैट 7, 22 मंदिर रोड"
    assert renamed("ஸ்டேஷன் ரோடு இல்ல, கோவில் ரோடு", Address("ஃபிளாட் 7, 22 ஸ்டேஷன் ரோடு", "")).line1 == "ஃபிளாட் 7, 22 கோவில் ரோடு"


@pytest.mark.parametrize("message", [
    "not Station Road", "is it Station Road or Temple Road?", "not Wednesday, Thursday", "not cash, online", "Station Road is right", "yes", "why Station Road",
    "not Market Street, it's Temple Road"])                   # Market Street is not on the card
def test_anything_else_changes_nothing(message):
    assert not renamed(message, CARD)


@pytest.mark.parametrize("message, line1", [
    ("sorry i wrote it wrong before, it is 18 Canal Road", "18 Canal Road"),
    ("we have shifted, new address is 18 Canal Road", "18 Canal Road"),
    ("address thappa pottuten, 18 Canal Road", "18 Canal Road")])
def test_talk_around_an_address_stays_out_of_it(message, line1):
    assert rules.read(message, "address", "", 799).address.line1 == line1


def test_no_digit_of_the_address_reaches_the_ai():
    assert "18" not in safety.for_model("we have shifted, new address is 18 Canal Road", "address", "")
