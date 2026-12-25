"""We ask "should we send it back?" and the customer says "yes, I will take the parcel". That yes is for the parcel."""
import itertools

import pytest

from app.agent import decide, rules
from app.agent.types import Parcel, State

PARCEL = Parcel(reason="CUSTOMER_REFUSED", cod_amount=799)


def after_the_return_question(message: str, first: str = "i dont want it"):
    asked = decide.decide(State(), rules.read(first, "", "", 799), PARCEL, lambda pincode: True).state
    assert asked.asked == "return" and asked.proposal
    return decide.decide(asked, rules.read(message, "return", "", 799), PARCEL, lambda pincode: True)


def written(message: str, **more) -> list:
    return [write["kind"] if isinstance(write, dict) else write for write in after_the_return_question(message, **more).writes]


WANTED = {
    "english": (("yes", "ok", "sure", "no problem"),
                ("i will take it", "ill accept the parcel", "i will pay cash", "i'll be home now", "let me take it", "my wife will receive it",
                 "i have the money now", "try once more", "one more chance please", "i want to keep it", "i will take it back")),
    "hinglish": (("haan", "ok", "haan ji", "theek hai"),
                 ("le lunga", "main lunga", "parcel le lungi", "rakh lunga", "mujhe lena hai", "paise de dunga", "paise ready hai",
                  "main ghar par hu", "phir se bhejo", "ek baar aur try karo", "chahiye")),
    "hindi": (("हां", "ठीक है", "जी हां"),
              ("ले लूंगा", "मैं ले लूँगी", "रख लूंगा", "मुझे लेना है", "पैसे दे दूंगा", "पैसे तैयार हैं", "घर पर रहूंगी", "दोबारा भेजो", "चाहिए")),
    "tamil": (("ஆமா", "சரி", "ஓகே"),
              ("வாங்கிக்கிறேன்", "நான் எடுத்துக்கறேன்", "வேணும்", "பணம் தரேன்", "பணம் ரெடி", "வீட்ல இருப்பேன்", "இன்னொரு தடவை வாங்க")),
    "tanglish": (("aama", "seri", "ok"),
                 ("vangikaren", "naan eduthukaren", "venum", "panam tharen", "panam ready", "veetla irupen", "innoru thadava vaanga")),
}


@pytest.mark.parametrize("message", [f"{first} {rest}" for firsts, rests in WANTED.values() for first, rest in itertools.product(firsts, rests)])
def test_a_yes_to_the_parcel_never_sends_it_back(message):
    assert written(message) == []


@pytest.mark.parametrize("first", ["cancel it", "nahi chahiye", "வேண்டாம்", "send it back"])
def test_it_holds_however_the_question_came_up(first):
    assert written("yes i will take the parcel", first=first) == []
    assert written("yes", first=first) == ["rto"]


def test_it_goes_on_with_the_delivery():
    after = after_the_return_question("yes i will take the parcel")
    assert after.state.asked in ("when", "confirm") and not after.state.returned


@pytest.mark.parametrize("message", [
    "yes", "yes take it back", "ok i will not take it", "yes i will not accept it", "yes never come again", "sure, i will take another one from the shop",
    "haan nahi rakhna hai", "haan lena hi nahi hai", "haan le jao", "ok dukan se le lunga", "haan dobara mat bhejo", "haan kisi ko nahi chahiye",
    "हां नहीं रखना है", "ठीक है दोबारा मत भेजो", "जी हां नहीं लूंगा", "हां दुकान से ले लूंगा",
    "ஆமா எடுத்துக்க மாட்டேன்", "சரி கடையில வாங்கிக்கிறேன்", "ஓகே மறுபடியும் வர வேண்டாம்", "aama eduthuka maaten", "seri vera vangikaren"])
def test_a_yes_to_the_return_still_does(message):
    assert written(message) == ["rto"]


@pytest.mark.parametrize("message", ["thirumba anuppadheenga", "திரும்ப அனுப்பாதீங்க", "திரும்ப அனுப்ப வேண்டாம்", "wapas mat bhejo", "dont send it back"])
def test_do_not_send_it_back_is_no_refusal(message):
    assert written(message) == []


def test_street_names_keep_their_words():
    """"Naya", "dusri" and "vera" mean another one only as an answer to that question."""
    assert rules.read("Flat 5, Naya Nagar, Mira Road 401107", "address").address.line1 == "Flat 5, Naya Nagar, Mira Road"
    assert "दूसरी गली" in rules.read("मकान नंबर १७, दूसरी गली, इंदिरानगर, बेंगलुरु 560038", "address").address.line1
