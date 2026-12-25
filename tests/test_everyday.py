"""Questions people ask before they agree to anything. Each gets its own answer, in the customer's language,
and none of them books, returns or changes anything."""
import pytest

from app.agent import decide, everyday, rules
from app.agent.texts import TEXTS
from app.agent.types import Parcel, State

ASKED = {
    "next_time": ["what if I am not home", "ghar pe koi nahi mila to kya hoga", "घर पर नहीं मिला तो क्या होगा", "வீட்டுல யாரும் இல்லன்னா என்ன ஆகும்"],
    "no_reply": ["what happens if I dont reply", "agar reply nahi kiya to kya hoga"],
    "pickup": ["can I collect it from your office", "office se khud le jau kya", "ஆபீஸ்ல வந்து வாங்கிக்கலாமா", "office la vandhu vangikalama"],
    "new_phone": ["can i change the phone number", "फोन नंबर बदलना है", "call on 9876543210 instead", "mera dusra number 9876543210 hai",
                  "9876543210 pe call karo", "இந்த நம்பருக்கு கூப்பிடுங்க 9876543210"],
    "no_money": ["cash is not ready", "cash ready nahi hai", "paise kam hai", "पैसे कम हैं", "panam ready illa", "பணம் ரெடி இல்ல"],
    "slots": ["what are the slots", "until what time is the evening slot", "subah matlab kitne baje", "शाम का स्लॉट कितने बजे तक है"],
    "fixed": ["is the date fixed", "is it booked", "did you book it", "booking ho gayi kya", "बुक हो गया क्या", "book panniteengala"],
    "returned": ["did you send it back", "is my parcel cancelled", "wapas bhej diya kya", "रिटर्न हो गया क्या", "return panniteengala"],
    "change_later": ["can i change the date later", "baad me date badal sakta hu kya", "क्या मैं बाद में तारीख बदल सकता हूं", "அப்புறம் தேதி மாத்த முடியுமா"],
    "courier": ["which courier is it", "कौन सा कूरियर है", "எந்த கூரியர்", "endha courier"],
    "reminder": ["will you send a reminder"],
    "tracking": ["tracking number please", "tracking number do"],
    "who": ["aap insaan ho ya bot"],
    "how_got": ["why do you need my address"],
    "other": ["how many attempts are left", "do i need to show id", "how long will the rider wait", "is it returnable after delivery",
              "will both come together", "dono item aayenge kya", "क्या दोनों आएंगे", "rendum varuma", "ரெண்டும் வருமா"],
}


@pytest.mark.parametrize("expecting", ["when", "confirm", "return"])
@pytest.mark.parametrize("question, message", [(name, message) for name, messages in ASKED.items() for message in messages])
def test_the_question_is_known_and_is_no_answer_to_ours(question, message, expecting):
    said = rules.read(message, expecting, "", 799)
    assert said.question == question
    assert said.reply == "" and not said.asks & {"return", "not_ordered", "deliver", "address", "prepaid"}, said


def test_every_question_has_an_answer_in_four_languages():
    for name, _ in everyday.QUESTIONS:
        assert len(TEXTS[f"answer_{name}"]) == 4, name


@pytest.mark.parametrize("message", ["does the box have a warranty card", "is it heavy?", "kya isme bill milega?"])
def test_a_question_we_cannot_answer_gets_an_honest_reply(message):
    out = decide.decide(State(asked="when"), rules.read(message, "when", "en", 0), Parcel(reason="CUSTOMER_NOT_REACHABLE"), lambda pincode: True)
    assert ("answer_other", {}) in out.say and ("not_understood", {}) not in out.say and not out.writes


@pytest.mark.parametrize("message", ["can my neighbour take it", "padosi le sakta hai kya", "पड़ोसी ले सकता है क्या", "பக்கத்து வீட்டுல குடுக்கலாமா", "pakkathu veetla kudukalama"])
def test_a_wish_for_the_courier_is_acknowledged_at_once(message):
    out = decide.decide(State(asked="when"), rules.read(message, "when", "en", 0), Parcel(reason="CUSTOMER_NOT_REACHABLE"), lambda pincode: True)
    assert ("someone_else", {}) in out.say and out.state.asked == "when" and not out.writes


@pytest.mark.parametrize("message", ["the rider wrote that I refused but I did not", "maine to mana nahi kiya tha", "मैंने मना नहीं किया", "naan vendam nu sollala"])
def test_a_false_refusal_is_marked_and_the_visit_is_offered(message):
    out = decide.decide(State(asked="return"), rules.read(message, "return", "en", 0), Parcel(reason="CUSTOMER_REFUSED"), lambda pincode: True)
    assert ("NOBODY_CAME", {}) in out.events and out.state.asked != "return" and not out.writes


def answer(message, asked="when", reason="CUSTOMER_NOT_REACHABLE", **state):
    return decide.decide(State(asked=asked, **state), rules.read(message, asked, "en", 0), Parcel(reason=reason), lambda pincode: True)


@pytest.mark.parametrize("message", [
    "send it to my shop instead", "deliver at my brothers home", "bring it to my clinic", "send it to a different location", "deliver to my shop tomorrow morning",
    "meri dukaan pe bhej do", "bhai ke ghar bhej do", "kisi aur jagah bhejna hai", "मेरी दुकान पर भेज दो", "भाई के घर भेज दो", "kadaiku anuppunga",
    "கடைக்கு அனுப்புங்க", "मेरे ऑफिस भेज दो", "yes send to my shop", "address is still wrong"])
@pytest.mark.parametrize("asked", ["when", "confirm"])
def test_another_place_never_becomes_a_visit_to_the_old_address(message, asked):
    out = answer(message, asked)
    assert "address" in rules.read(message, asked, "en", 0).asks
    assert not out.writes and out.state.asked in ("address", "house")


@pytest.mark.parametrize("message", ["i will be at the hospital", "come to the gym gate", "bhai ke ghar pe hu, kal bhej do", "gaon ja raha hu, 24 ko aana",
                                     "friend will collect it from my place", "come at a different time", "kal subah bhej do bhai"])
def test_a_place_in_passing_is_no_new_address(message):
    assert "address" not in rules.read(message, "when", "en", 0).asks


@pytest.mark.parametrize("message", ["waiting for you since morning", "3 din se wait kar raha hu", "subah se wait kar raha hu", "सुबह से इंतज़ार कर रहा हूँ",
                                     "moonu naala wait panren", "காலைல இருந்து வெயிட் பண்றேன்", "you always come late", "kabhi time pe nahi aate"])
def test_a_long_wait_gets_an_apology_and_names_no_time(message):
    said = rules.read(message, "when", "en", 0)
    assert "upset" in said.asks and not (said.day or said.slot or "later" in said.asks)


def test_waiting_since_yesterday_does_not_hide_the_day_that_follows():
    said = rules.read("waiting since yesterday, come tomorrow evening", "when", "en", 0)
    assert "upset" in said.asks and said.day and said.slot


@pytest.mark.parametrize("message", ["come again", "you can come again", "same address, just come again", "can you come again"])
def test_come_again_is_a_wish_for_the_parcel(message):
    said = rules.read(message, "when", "en", 0)
    assert "deliver" in said.asks and "repeat" not in said.asks


def test_come_again_with_a_question_mark_asks_us_to_repeat():
    assert "repeat" in rules.read("sorry, come again?", "when", "en", 0).asks


@pytest.mark.parametrize("message", ["security didnt let him in", "guard ne andar nahi aane diya", "gate was locked", "lift not working so he went back"])
def test_trouble_at_the_gate_leads_to_another_visit(message):
    out = answer(message)
    assert out.state.asked == "when" and ("not_understood", {}) not in out.say and not out.writes


def test_no_cash_is_met_with_the_two_ways_out():
    parcel = Parcel(reason="COD_NOT_READY", cod_amount=499)
    out = decide.decide(State(asked="when"), rules.read("cash ready nahi hai", "when", "en", 499), parcel, lambda pincode: True)
    assert out.say[0][0].startswith("answer_no_money") and not out.writes and out.state.asked == "when"


def test_a_saved_address_is_shown_and_not_asked_for_again():
    out = answer("address galat hai", address_saved=True)
    assert out.say[0][0] == "address_is_saved" and out.state.asked == "when"
