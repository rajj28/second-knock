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
    "new_phone": ["can i change the phone number", "फोन नंबर बदलना है"],
    "slots": ["what are the slots", "until what time is the evening slot", "subah matlab kitne baje", "शाम का स्लॉट कितने बजे तक है"],
    "fixed": ["is the date fixed", "is it booked", "did you book it", "booking ho gayi kya", "बुक हो गया क्या", "book panniteengala"],
    "returned": ["did you send it back", "is my parcel cancelled", "wapas bhej diya kya", "रिटर्न हो गया क्या", "return panniteengala"],
    "change_later": ["can i change the date later", "baad me date badal sakta hu kya", "क्या मैं बाद में तारीख बदल सकता हूं", "அப்புறம் தேதி மாத்த முடியுமா"],
    "courier": ["which courier is it", "कौन सा कूरियर है", "எந்த கூரியர்", "endha courier"],
    "reminder": ["will you send a reminder"],
    "tracking": ["tracking number please", "tracking number do"],
    "who": ["aap insaan ho ya bot"],
    "how_got": ["why do you need my address"],
    "other": ["how many attempts are left", "do i need to show id", "how long will the rider wait", "is it returnable after delivery"],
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
