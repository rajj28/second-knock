"""Questions people ask before they agree to anything. Each gets its own answer, in the customer's language,
and none of them books, returns or changes anything."""
from datetime import date, datetime

import pytest

from app.agent import decide, everyday, rules
from app.agent.texts import TEXTS
from app.agent.types import Address, Parcel, State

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
    for name in {name for name, _ in everyday.QUESTIONS} - {"why"}:      # "why" is answered with the reason the courier noted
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


@pytest.mark.parametrize("message", ["i ordered it by mistake", "galti se order ho gaya", "गलती से ऑर्डर हो गया", "my son ordered it without telling me"])
def test_an_order_made_by_mistake_is_offered_a_return(message):
    out = answer(message)
    assert out.state.asked == "return" and not out.writes


@pytest.mark.parametrize("message, question", [
    ("rider ne change nahi diya", "change"), ("i only have a 2000 note", "change"), ("paisa to maine online de diya tha", "paid"),
    ("pehle dikhao phir paisa", "open_box"), ("the amount is different from what i saw on the site", "wrong_amount"),
    ("what is wrong with my address", "why"), ("address me kya galat hai", "why"), ("पते में क्या गलत है", "why"), ("அட்ரஸ்ல என்ன தப்பு", "why"),
    ("i gave full address while ordering", "which_address"), ("order karte time pura address diya tha", "which_address"),
    ("मैंने पूरा पता दिया था", "which_address"), ("ஆர்டர் பண்ணும்போது முழு முகவரி கொடுத்தேன்", "which_address")])
def test_a_remark_about_money_or_the_address_gets_its_answer(message, question):
    said = rules.read(message, "when", "", 799)
    assert said.question == question and said.reply == "" and not said.asks & {"return", "prepaid", "address"}, said


@pytest.mark.parametrize("message", ["i gave my old address by mistake", "galat address diya tha", "पुराना पता दे दिया था", "ghar shift kar liya hai",
                                     "हमने घर बदल लिया है", "veedu maathitom", "வீடு மாத்திட்டோம்"])
def test_an_old_address_or_a_move_needs_the_new_address(message):
    out = answer(message, asked="address", reason="ADDRESS_ISSUE")
    assert out.state.asked == "address" and ("not_understood", {}) not in out.say and not out.writes


@pytest.mark.parametrize("message", ["let me ask my wife", "i will talk to my wife and confirm by evening", "kal tak confirm kar dunga", "wife se puch ke bataunga"])
def test_they_want_to_ask_at_home_first(message):
    said = rules.read(message, "when", "", 799)
    assert "later" in said.asks and not (said.day or said.slot) and "someone_else" not in said.asks


def test_the_courier_may_ask_for_the_house():
    assert "later" not in rules.read("sharma ji ka ghar puchh lena", "address", "", 799).asks


@pytest.mark.parametrize("message", ["salary aane ke baad bhejna", "after my salary comes", "सैलरी आने के बाद भेजना"])
def test_salary_first_means_no_visit_is_proposed_yet(message):
    parcel = Parcel(reason="COD_NOT_READY", cod_amount=799)
    out = decide.decide(State(asked="when"), rules.read(message, "when", "", 799), parcel, lambda pincode: True)
    assert out.state.asked == "when" and not out.writes and out.say[0][0].startswith("answer_no_money")


@pytest.mark.parametrize("message", ["haan par salary aane ke baad hi", "yes but only after my salary comes", "ஆமா ஆனா சம்பளம் வந்தா தான்"])
def test_yes_when_the_salary_comes_is_no_yes(message):
    assert rules.read(message, "confirm", "", 799).reply != "yes"


def day(message: str, asked: str = "when"):
    said = rules.read(message, asked, "", 799)
    return said.day and said.day.isoformat(), said


@pytest.mark.parametrize("message", ["thursday se pehle nahi", "not before thursday", "thursday se pehle mat aana", "गुरुवार से पहले नहीं", "viyalan ku munnadi vendam",
                                     "வியாழனுக்கு முன்னாடி வேண்டாம்", "24 se pehle nahi", "not before 24", "23 ke baad", "after 23", "23 kku apram"])
def test_the_first_day_that_suits_them(message, fake_clock):
    found, said = day(message)
    assert found == "2026-12-24" and not said.not_days and "return" not in said.asks


@pytest.mark.parametrize("message, wanted", [
    ("தர்ஸ்டே வாங்க", "2026-12-24"), ("வெட்னஸ்டே வாங்க", "2026-12-23"), ("டியூஸ்டே", "2026-12-22"), ("புதனுக்கு வாங்க", "2026-12-23"), ("வியாழனே வாங்க", "2026-12-24"),
    ("24ம் தேதிக்கு", "2026-12-24"), ("24ஆம் தேதி வாங்க", "2026-12-24"), ("இருபத்தி நாலு தேதி", "2026-12-24"), ("गुरु को आइए", "2026-12-24"), ("बीरवार को", "2026-12-24"),
    ("बृहस्पत को", "2026-12-24"), ("बुद्धवार", "2026-12-23"), ("मंगल", "2026-12-22"), ("jumerat ko", "2026-12-24"), ("chevvai kizhamai", "2026-12-22")])
def test_more_ways_to_name_a_day(message, wanted, fake_clock):
    found, said = day(message)
    assert found == wanted and said.reply == ""


def test_the_tamil_24th_holds_no_yes(fake_clock):
    assert day("24ஆம் தேதி", "confirm")[1].reply == "" and day("ஆம்", "confirm")[1].reply == "yes"


@pytest.mark.parametrize("message", ["मंगल पांडे रोड, 14, पुणे 411021", "சனி பகவான் கோயில் பக்கத்துல"])
def test_a_day_inside_the_name_of_a_place_is_no_day(message, fake_clock):
    assert day(message, "address")[0] is None


@pytest.mark.parametrize("message", ["gate number 3 se aana", "come from gate no 2", "ask for sharma ji's house, everyone knows", "sharma ji ka ghar"])
def test_directions_do_not_replace_the_street(message):
    said = rules.read(message, "address", "", 799)
    assert said.address.landmark and not said.address.line1


def test_a_missing_flat_number_goes_in_front_of_the_street():
    assert rules.read("flat number is missing, its 402", "address", "", 799).address.line1 == "Flat 402"
    assert rules.read("402, gate number 2, green park society, pune 411021", "address", "", 799).address.line1.startswith("402")


@pytest.mark.parametrize("message", ["subah 9 baje ya 11 baje", "9 ya 11", "subah ya shaam", "cash ya online", "kal ya parso", "10 baje ya phir 11 baje"])
def test_ya_between_two_things_means_or(message, fake_clock):
    assert rules.read(message, "confirm", "", 799).reply != "yes"


@pytest.mark.parametrize("message", ["ya", "ya ok", "ya sure", "ya tomorrow", "ya morning is fine"])
def test_ya_at_the_start_means_yes(message, fake_clock):
    assert rules.read(message, "confirm", "", 799).reply == "yes"


@pytest.mark.parametrize("message", ["i never got any call", "i have no missed calls", "there was no missed call", "kisi ne call nahi kiya", "किसी ने कॉल नहीं किया",
                                     "எந்த போனும் வரல", "my phone was on all day", "mera phone to on tha", "he called once and cut", "ek ring karke kaat diya"])
def test_nobody_rang_them(message):
    said = rules.read(message, "when", "", 799)
    assert "nobody_came" in said.asks and said.reply == "" and not said.asks & {"no_call", "missed_it", "return"}, said


@pytest.mark.parametrize("message", ["no call needed, just come tomorrow", "no calls please", "no call before coming please", "my phone is on, come tomorrow"])
def test_a_wish_about_calls_is_no_complaint(message, fake_clock):
    assert "nobody_came" not in rules.read(message, "when", "", 799).asks


@pytest.mark.parametrize("message, question", [
    ("when did he call", "why"), ("rider kab aaya tha", "why"), ("राइडर कब आया था", "why"), ("which number did he call from", "rider"), ("kis number se call kiya tha", "rider"),
    ("when will he come", "when"), ("same address?", "which_address"), ("address same na?", "which_address"), ("is the address the same", "which_address")])
def test_questions_about_the_last_and_the_next_visit(message, question):
    assert rules.read(message, "when", "", 799).question == question


@pytest.mark.parametrize("message", ["tell him to call", "fine but tell him to call", "usko bolo call kare", "उनको बोलो कॉल करें", "avara call panna sollunga"])
def test_the_rider_is_to_call(message):
    assert "call_first" in rules.read(message, "confirm", "", 799).asks


@pytest.mark.parametrize("message", ["799 is too much", "amount bahut zyada hai", "799 ரொம்ப அதிகம்"])
def test_the_price_is_too_high_for_them(message):
    assert "discount" in rules.read(message, "confirm", "", 799).asks


@pytest.mark.parametrize("message", ["everything ok but my flat is 14 not 12", "all correct but my flat is 14 not 12", "rest is ok but flat is 14 not 12", "all good but flat number is 14"])
def test_everything_is_fine_but_the_flat(message):
    assert rules.read(message, "confirm", "", 799).address.line1 == "Flat 14"


def test_everything_is_fine_but_a_part_without_its_new_value():
    assert "pincode" in rules.read("everything is ok except the pincode", "confirm", "", 799).asks
    assert "address" in rules.read("everything is right except the flat number", "confirm", "", 799).asks


def _after_a_no(message):
    """The answer to "Shall we send it back to the seller?"."""
    parcel = Parcel(reason="CUSTOMER_REFUSED", cod_amount=799)
    asked = decide.decide(State(), rules.read("i dont want it", "", "", 799), parcel, lambda pincode: True).state
    return decide.decide(asked, rules.read(message, "return", "", 799), parcel, lambda pincode: True)


@pytest.mark.parametrize("message", [
    "no need to return", "no need to cancel it", "please dont send it back", "i dont want to rto", "stop, dont send the parcel back", "stop, dont rto",
    "mat bhejo wapas", "haan bhai wapas mat bhejo", "wapas bhejne ki koi zarurat nahi", "return karne ki jarurat nahi hai", "cancel nahi karna",
    "कैंसल नहीं करना", "मत भेजो वापस", "वापस भेजने की कोई ज़रूरत नहीं", "anuppadheenga thiruppi", "anupa vendam parcel thiruppi", "அனுப்பாதீங்க திருப்பி"])
def test_nothing_goes_back_when_they_say_not_to(message):
    decision = _after_a_no(message)
    assert not decision.writes and decision.status != "stopped"


@pytest.mark.parametrize("message", [
    "yes", "return it i dont want it", "i dont want it return it", "please cancel i dont want it", "do rto", "no need, return it", "yes cancel it dont call again",
    "cancel karo zarurat nahi hai", "haan return karo dobara mat aana", "wapas le jao nahi chahiye", "वापस ले जाओ नहीं चाहिए",
    "thiruppi anuppidunga enaku vendam", "return pannidunga marupadi varadheenga", "ரிட்டர்ன் பண்ணிடுங்க எனக்கு வேண்டாம்"])
def test_a_return_asked_for_twice_is_carried_out(message):
    assert [write["kind"] if isinstance(write, dict) else write.kind for write in _after_a_no(message).writes] == ["rto"]


@pytest.mark.parametrize("message", [
    "ok don't come", "yes don't send it now", "ok please dont come", "yes i am out so dont bring it now", "haan mat aao", "ok bhejna mat", "haan abhi mat aana",
    "हाँ मत आना", "ठीक है अभी मत आओ", "sari varadheenga", "சரி வராதீங்க", "ok but please change it", "haan par badlo", "சரி மாத்துங்க"])
def test_yes_but_do_not_come_books_nothing(message):
    shown = [{"kind": "reattempt", "payload": {"date": "2026-12-28", "slot": "morning", "note": ""}}]
    state = State(asked="confirm", day="2026-12-28", slot="morning", proposal=shown)
    parcel = Parcel(reason="CUSTOMER_NOT_REACHABLE", cod_amount=799)
    assert decide.decide(state, rules.read("yes", "confirm", "", 799), parcel, lambda pincode: True).writes
    assert not decide.decide(state, rules.read(message, "confirm", "", 799), parcel, lambda pincode: True).writes


@pytest.mark.parametrize("message", ["dont come late", "yes no need to call", "haan call mat karna", "yes dont ring the bell", "yes dont worry"])
def test_yes_with_a_wish_is_still_a_yes(message):
    assert rules.read(message, "confirm", "", 799).reply != "no"


@pytest.mark.parametrize("message", ["dont come in the morning please", "please dont send it in the morning", "dont come in the morning ok", "no need to come in the morning please"])
def test_please_belongs_to_the_dont(message, fake_clock):
    said = rules.read(message, "when", "", 799)
    assert not said.slot and "morning" in said.not_slots


@pytest.mark.parametrize("message", ["dont come", "no need to come", "no need to send it", "please dont come again", "vara vendam", "வர வேண்டாம்"])
def test_do_not_come_asks_about_a_return(message):
    said = rules.read(message, "when", "", 799)
    assert "return" in said.asks and "deliver" not in said.asks


@pytest.mark.parametrize("message", ["dont come now", "dont send it now", "no need to come now", "abhi mat aana", "अभी मत आना", "abhi mat bhejo", "ippo varadheenga", "இப்போ வராதீங்க"])
def test_do_not_come_now_means_later(message):
    said = rules.read(message, "when", "", 799)
    assert said.asks & {"later", "no_visit"} and not said.asks & {"return", "deliver", "soonest"}


@pytest.mark.parametrize("message", [
    "block me", "please block me", "sandesh mat bhejo", "disturb mat karo please", "arre mujhe pareshan mat karo",
    "disturb mat karo samjhe", "en number ah eduthudunga", "en number ah delete pannunga", "delete number",
    "குறுஞ்செய்தி அனுப்பாதீங்க", "டிஸ்டர்ப் பண்ணாதீங்க", "डिस्टर्ब मत करो",
])
def test_more_ways_to_say_stop(message):
    for asked in ("when", "confirm", "return", "address"):
        assert rules.read(message, asked, "", 799).stop, (asked, message)


@pytest.mark.parametrize("message", [
    "dont message, call me", "message mat karo call karo", "मैसेज मत करो कॉल करो", "message pannadheenga call pannunga",
    "மெசேஜ் பண்ணாதீங்க கால் பண்ணுங்க", "dont message at night", "dont cancel, stop", "h block me", "tower 5 b block me",
    "same block me rehta hu", "in a meeting, disturb mat karo", "stop at the gate", "bus stop ke paas",
])
def test_these_are_not_a_stop(message):
    for asked in ("when", "confirm", "return", "address"):
        assert not rules.read(message, asked, "", 799).stop, (asked, message)


def _on_the_card(message, reason="CUSTOMER_NOT_REACHABLE", **details):
    """The card shows Wednesday 23 December, morning."""
    state, parcel = State(asked="confirm", day="2026-12-23", slot="morning", **details), Parcel(reason=reason, cod_amount=799)
    state.proposal = decide._proposal(state, parcel)
    return decide.decide(state, rules.read(message, "confirm", "", 799), parcel, lambda pincode: True)


@pytest.mark.parametrize("message, day, slot", [
    ("22 chalega", "2026-12-22", "morning"), ("yes 24", "2026-12-24", "morning"), ("haan 24 pakka", "2026-12-24", "morning"),
    ("24 का ही ठीक है", "2026-12-24", "morning"), ("24 ஓகே வா", "2026-12-24", "morning"), ("24 👍", "2026-12-24", "morning"),
    ("yes 5", "2026-12-23", "evening"), ("5 chalega", "2026-12-23", "evening"), ("ok 3", "2026-12-23", "afternoon"),
    ("yes, a day earlier", "2026-12-22", "morning"), ("ek din pehle", "2026-12-22", "morning"), ("ஒரு நாள் முன்னாடி", "2026-12-22", "morning"),
])
def test_a_yes_with_another_number_books_nothing(fake_clock, message, day, slot):
    decision = _on_the_card(message)
    assert not decision.writes and (decision.state.day, decision.state.slot) == (day, slot)


@pytest.mark.parametrize("message", ["yes 23", "23 chalega", "23 works", "23 is fine", "ok 10", "yes 23 morning"])
def test_a_yes_that_repeats_the_card_books_it(fake_clock, message):
    assert [write["kind"] for write in _on_the_card(message).writes] == ["reattempt"]


@pytest.mark.parametrize("message", ["yes 24", "24 is correct", "haan 24 sahi hai"])
def test_the_number_may_be_their_flat(fake_clock, message):
    decision = _on_the_card(message, "ADDRESS_ISSUE", line1="Flat 24, Rose Apartments", landmark="City Mall", city="Pune", pincode="411021")
    assert [write["kind"] for write in decision.writes] == ["address", "reattempt"]


@pytest.mark.parametrize("message, day, slot", [
    ("6", 6, ""), ("yes 6", 6, ""), ("6 chalega", 6, ""), ("6 aana", 6, ""), ("6 evening", 6, "evening"), ("5 nahi 6", 6, ""), ("6 or 7", 6, ""),
    ("6 baje", None, "evening"), ("9", None, "morning"), ("5 pm", None, "evening"), ("1", None, ""),
])
def test_small_numbers_in_january(fake_clock, message, day, slot):
    fake_clock.time = fake_clock.time.replace(year=2027, month=1, day=4)
    said = rules.read(message, "when", "", 799)
    assert (said.day and said.day.day, said.slot) == (day, slot)


@pytest.mark.parametrize("message", ["yes, 24, thanks", "ok 24, thank you so much", "yes 24, i will be home that day", "24, main ghar pe rahunga"])
def test_a_number_and_then_other_words(fake_clock, message):
    assert rules.read(message, "confirm", "", 799).day.day == 24


@pytest.mark.parametrize("message", ["24, Gandhi Nagar, 600020", "भेज दो: 24, नेहरू स्ट्रीट, 600020", "24, நேரு தெரு, 600020"])
def test_a_number_before_a_street_is_the_house(fake_clock, message):
    said = rules.read(message, "when", "", 799)
    assert said.day is None and said.address.line1.startswith("24") and said.address.pincode == "600020"


ON_THE_CARD = {"line1": "Flat 12, Rose Apartments", "landmark": "City Mall", "city": "Pune", "pincode": "411021"}


@pytest.mark.parametrize("message", [
    "ok, there is a mistake", "yes but one correction", "almost correct", "not exactly", "not fully correct", "ok something is missing", "ok you missed my flat number", "i will send the correct address",
    "ok let me type it again", "ok this is my old address", "ok i dont live there now", "haan bas ek correction", "ok kuch missing hai", "sahi address bhejta hu", "ok yeh purana address hai", "lagbhag sahi",
    "सही पता भेजता हूँ", "थोड़ी गलती है", "कुछ छूट गया", "ஒரு தப்பு இருக்கு", "மறுபடி எழுதுறேன்", "correct address anupuren", "chinna thappu iruku",
])
def test_a_correction_is_not_a_yes(fake_clock, message):
    decision = _on_the_card(message, "ADDRESS_ISSUE", **ON_THE_CARD)
    assert not decision.writes and decision.state.asked == "address"


@pytest.mark.parametrize("message", [
    "use my old address", "ok keep the old address", "dont change the address", "ok leave the address as it is", "forget the address change", "ok purana address hi rakho", "address mat badlo",
    "पुराना पता ही रखो", "पता मत बदलो", "பழைய முகவரியே வைங்க", "முகவரி மாத்தாதீங்க", "pazhaya address eh vainga", "address maathadhinga",
])
def test_the_old_address_stays(fake_clock, message):
    state = State(asked="confirm", day="2026-12-23", slot="morning", **ON_THE_CARD)
    parcel = Parcel(reason="CUSTOMER_NOT_REACHABLE", cod_amount=799, address=Address("14 Lake Road", "", "Pune", "411045"))
    state.proposal = decide._proposal(state, parcel)
    decision = decide.decide(state, rules.read(message, "confirm", "", 799), parcel, lambda pincode: True)
    assert not decision.writes and [change["kind"] for change in decision.state.proposal] == ["reattempt"]


@pytest.mark.parametrize("message", [
    "yes but cash", "ok keep it cash", "ok i will pay when i get it", "haan lekin cash", "ok payment mat badlo", "ok delivery pe dunga", "ok parcel milne ke baad dunga", "हाँ लेकिन कैश", "डिलीवरी पर दूंगा",
    "கேஷ் மட்டும்", "பார்சல் வந்ததும் தரேன்", "cash mattum", "ok online la panna maaten", "forget online, i will pay cash", "online rehne do cash dunga", "ऑनलाइन नहीं, कैश दूंगा", "ஆன்லைன் வேண்டாம், கேஷ் தரேன்", "cash hi rehne do",
])
def test_the_payment_stays_cash(fake_clock, message):
    decision = _on_the_card(message, "COD_NOT_READY", prepaid=True)
    assert not decision.writes and not decision.state.prepaid


@pytest.mark.parametrize("message", ["ok i already paid", "ok maine pay kar diya", "ok sochne do"])
def test_no_yes_to_paying_online(fake_clock, message):
    assert not _on_the_card(message, "COD_NOT_READY", prepaid=True).writes


@pytest.mark.parametrize("message", ["yes online", "haan gpay kar dunga", "online kar do", "हाँ ऑनलाइन", "ஆமா யுபிஐ", "yes, before the delivery i will pay online"])
def test_a_yes_to_paying_online(fake_clock, message):
    assert [write["kind"] for write in _on_the_card(message, "COD_NOT_READY", prepaid=True).writes] == ["prepaid", "reattempt"]


@pytest.mark.parametrize("message", ["leave cash, i will pay online", "ghar pe cash nahi hai online karunga", "no cash, online", "cash rehne do, paytm se kar deta hu", "कैश रहने दो, ऑनलाइन कर दूंगा", "not cash, upi"])
def test_no_cash_but_online(fake_clock, message):
    assert _on_the_card(message, "COD_NOT_READY", prepaid=True).state.prepaid



@pytest.mark.parametrize("message", ["5ந்தேதி", "5ந்தேதி அனுப்புங்க", "5m thethi", "5th thethi vaanga", "5 thethila anupunga", "5 am thethi", "evening 5th", "5 ko shaam ko"])
def test_a_tamil_date_in_january(fake_clock, message):
    fake_clock.time = datetime(2027, 1, 4, 10, 0, tzinfo=fake_clock.time.tzinfo)
    assert rules.read(message, "when", "", 799).day == date(2027, 1, 5)


@pytest.mark.parametrize("message, slot", [
    ("shaam 6", "evening"), ("evening 6", "evening"), ("शाम 6", "evening"), ("மாலை 6", "evening"), ("subah 10", "morning"), ("6 kku", "evening"), ("6க்கு", "evening"), ("after 6", "evening"), ("6 baje", "evening"),
    ("6 am", "morning"), ("6 am is fine", "morning"),
])
def test_an_hour_is_not_a_date_in_january(fake_clock, message, slot):
    fake_clock.time = datetime(2027, 1, 4, 10, 0, tzinfo=fake_clock.time.tzinfo)         # the 6th is two days away
    when = rules.read(message, "when", "", 799)
    assert (when.day, when.slot) == (None, slot)


@pytest.mark.parametrize("message", ["yes 20th", "20 tarikh theek hai", "yes 18 ko", "yes 20 dec", "20ம் தேதி ஓகே"])
def test_a_yes_with_a_past_date_books_nothing(fake_clock, message):
    decision = _on_the_card(message)
    assert not decision.writes and decision.say[0][0] == "slot_gone"
