"""What a "no" is about: the call, the return, the payment, the address, the messages. Never more than that."""
from datetime import date, datetime

import pytest

from app.agent import decide, rules
from app.agent.types import Address, Parcel, State

SAVED = Address("12 Lake Road", "", "Mumbai", "400013")


def play(messages, reason="CUSTOMER_NOT_REACHABLE"):
    """Each message is answered by the rules, with the parcel's saved address. Gives the last decision."""
    parcel, state = Parcel(reason=reason, cod_amount=799, address=SAVED), State()
    for message in messages:
        decision = decide.decide(state, rules.read(message, state.asked, "", 799), parcel, lambda pincode: pincode != "744101")
        state = decision.state
    return decision


@pytest.mark.parametrize("message", [
    "Friday evening, don't call me", "Friday evening. no calls please", "Friday evening, please don't return it", "friday shaam, return mat karna", "friday shaam ko, online nahi",
    "friday evening, phone mat karna", "शुक्रवार शाम, वापस मत करना", "शुक्रवार शाम, कॉल मत करना", "वेल्ली नहीं, शुक्रवार शाम", "வெள்ளிக்கிழமை மாலை, கால் பண்ண வேண்டாம்",
    "வெள்ளிக்கிழமை மாலை, ரிட்டர்ன் வேண்டாம்", "velli kizhamai evening, call panna vendam"])
def test_a_no_about_something_else_leaves_the_time_alone(fake_clock, message):
    fake_clock.time = datetime(2026, 12, 22, 10, 0, tzinfo=fake_clock.time.tzinfo)
    when = rules.read(message, "when", "", 799)
    assert (when.day, when.slot) == (date(2026, 12, 25), "evening")


@pytest.mark.parametrize("message", ["Friday evening does not work, morning does", "friday shaam ko mat aana", "வெள்ளிக்கிழமை மாலை வேண்டாம்"])
def test_a_no_to_the_time_still_counts(fake_clock, message):
    fake_clock.time = datetime(2026, 12, 22, 10, 0, tzinfo=fake_clock.time.tzinfo)
    assert rules.read(message, "when", "", 799).slot != "evening"


@pytest.mark.parametrize("message", ["i want nothing, stop messaging me", "no thanks, stop these messages", "kuch nahi chahiye, message band karo", "मुझे कुछ नहीं चाहिए, मैसेज बंद करो",
                                     "i never ordered it, stop messaging me", "naan order pannala, msg pannadhinga", "எனக்கு எதுவும் வேண்டாம், மெசேஜ் பண்ணாதீங்க"])
def test_stop_alone_does_not_send_the_parcel_back(fake_clock, message):
    for start in ([], ["i dont want it"]):
        out = play([*start, message], "CUSTOMER_REFUSED")
        assert [write["kind"] for write in out.writes] == ["opt_out"], (start, message)
        assert ("REFUSED_AT_STOP", {}) in out.events or message.startswith("no thanks")        # the desk sees it


@pytest.mark.parametrize("message", ["send it back and stop messaging me", "return it. STOP", "wapas bhej do aur message band karo", "ரிட்டர்ன் பண்ணுங்க, மெசேஜ் பண்ணாதீங்க"])
def test_stop_with_a_return_does_both(fake_clock, message):
    assert [write["kind"] for write in play([message], "CUSTOMER_REFUSED").writes] == ["rto", "opt_out"]


@pytest.mark.parametrize("message", ["naan order pannala", "நான் ஆர்டர் பண்ணல", "naanga order pannave illa"])
def test_i_did_not_order_is_not_i_did_not_refuse(message):
    said = rules.read(message, "when", "", 799)
    assert "not_ordered" in said.asks and "keep" not in said.asks


@pytest.mark.parametrize("message", ["naan refuse pannala", "நான் வேண்டாம்னு சொல்லல", "naan return pannala"])
def test_i_did_not_refuse_keeps_it(message):
    assert "keep" in rules.read(message, "when", "", 799).asks


@pytest.mark.parametrize("message", ["ok i understand", "ok got it", "theek hai samajh gaya", "ठीक है समझ गया", "seri puriyudhu", "சரி புரியுது"])
def test_understood_is_no_yes_to_a_return(fake_clock, message):
    assert not play(["i dont want it", message], "CUSTOMER_REFUSED").writes


@pytest.mark.parametrize("message", ["dont change the address", "no need to change the address", "address change nahi karna", "address badalna nahi hai", "पता नहीं बदलना है",
                                     "address maatha vendam", "அட்ரஸ் மாத்த வேண்டாம்"])
def test_the_address_stays(fake_clock, message):
    card = ["send it to Flat 9, Hill View, near City Mall, Pune 411021", "tomorrow evening"]
    out = play([*card, message], "ADDRESS_ISSUE")
    assert not out.writes and [change["kind"] for change in out.state.proposal] == ["reattempt"]      # only the visit is left on the card
    out = play(["tomorrow evening", message], "ADDRESS_ISSUE")
    assert not out.writes and out.say[0][0] == "nothing_changed" and out.state.asked == "confirm"


@pytest.mark.parametrize("message", ["use the old address", "leave it", "purane address pe hi bhej do", "chhodo, purana hi theek hai", "पुराने पते पर ही भेज दो", "பழைய அட்ரஸ்க்கே அனுப்புங்க"])
def test_back_to_the_old_address_after_a_refused_pincode(fake_clock, message):
    out = play(["tomorrow evening", "change the address to 22 Marina Street, Port Blair 744101", message], "ADDRESS_ISSUE")
    assert out.state.asked == "confirm" and [change["kind"] for change in out.state.proposal] == ["reattempt"]


def test_the_saved_address_typed_again_is_no_change(fake_clock):
    out = play(["12 lake road, Mumbai 400013, tomorrow evening"], "ADDRESS_ISSUE")
    assert [change["kind"] for change in out.state.proposal] == ["reattempt"]


@pytest.mark.parametrize("message", ["address maathanum", "அட்ரஸ் மாத்தணும்", "naye wale address pe bhejna, purane pe nahi"])
def test_a_new_address_is_wanted(message):
    said = rules.read(message, "confirm", "", 799)
    assert "address" in said.asks and not said.abusive


@pytest.mark.parametrize("message", ["no change", "the address is fine, no change", "edhuvum maatha vendam", "எதுவும் மாத்த வேண்டாம்"])
def test_no_change_is_a_yes_to_the_card(message):
    assert rules.read(message, "confirm", "", 799).reply == "yes"


@pytest.mark.parametrize("message", ["don't send it yet", "dont send the parcel until we talk", "abhi mat bhejo", "jab tak main na bolu mat bhejna", "जब तक मैं ना बोलूं मत भेजना"])
def test_not_yet_is_neither_a_visit_nor_a_return(fake_clock, message):
    for start in ([], ["tomorrow evening"]):
        out = play([*start, message])
        assert not out.writes and out.state.asked != "return" and ("not_understood", {}) not in out.say


@pytest.mark.parametrize("message", ["i will pay cash, remove the online payment", "i didn't say online", "online hatao, cash hi dunga", "ऑनलाइन वाला रहने दो", "naan online nu sollala"])
def test_the_payment_goes_back_to_cash_and_the_visit_stays(fake_clock, message):
    out = play(["i will pay online, tomorrow evening", message], "COD_NOT_READY")
    assert not out.writes and [change["kind"] for change in out.state.proposal] == ["reattempt"]


@pytest.mark.parametrize("message", ["send the link fast", "link jaldi bhejo", "लिंक जल्दी भेजना"])
def test_a_hurry_about_the_link_names_no_day(message):
    assert not rules.read(message, "when", "", 799).asks & {"anytime", "soonest"}


@pytest.mark.parametrize("message, day, slot", [("8 ku maathunga", date(2027, 1, 8), ""), ("5 ku mela", None, "evening"), ("flat 8 ku maathunga", None, "")])
def test_a_tamil_hour_and_a_tamil_date(fake_clock, message, day, slot):
    fake_clock.time = datetime(2027, 1, 5, 10, 0, tzinfo=fake_clock.time.tzinfo)
    when = rules.read(message, "confirm", "", 799)
    assert (when.day, when.slot) == (day, slot)


REFUSED = ["no {}, cash", "i dont want {}", "{} not needed", "cancel {}", "dont send {}", "{} nahi chahiye", "{} mat bhejo", "{} rehne do", "{} hata do", "{} ki zarurat nahi", "{} vendam", "{} venam", "{} cancel pannunga",
           "{} anuppadheenga", "{} theva illa"]
OF_HINDI = ["{} नहीं चाहिए", "{} मत भेजो", "{} रहने दो", "{} कैंसिल कर दो", "{} की ज़रूरत नहीं"]
OF_TAMIL = ["{} வேண்டாம்", "{} கேன்சல் பண்ணுங்க", "{} அனுப்பாதீங்க", "{} தேவையில்லை"]


def _said(things, forms):
    return [form.format(thing) for thing in things for form in forms]


@pytest.mark.parametrize("message", _said(["online payment", "upi", "link"], REFUSED) + _said(["ऑनलाइन पेमेंट", "लिंक"], OF_HINDI) + _said(["ஆன்லைன்", "லிங்க்"], OF_TAMIL))
def test_no_to_online_payment_is_no_return(fake_clock, message):
    out = play(["i will pay online, tomorrow evening", message], "COD_NOT_READY")
    assert not out.writes and [change["kind"] for change in out.state.proposal] == ["reattempt"], message


@pytest.mark.parametrize("message", _said(["refund", "exchange", "help", "otp"], REFUSED[1:]) + _said(["मदद", "रिफंड"], OF_HINDI) + _said(["உதவி", "கூப்பன்"], OF_TAMIL))
def test_no_to_something_else_is_no_return(fake_clock, message):
    out = play(["tomorrow evening", message])
    assert not out.writes and out.state.asked == "confirm" and out.state.day == "2026-12-22", message


@pytest.mark.parametrize("message", ["call venam", "call nahi chahiye", "i dont want a call", "calls not needed", "कॉल नहीं चाहिए", "கால் வேண்டாம்"])
def test_no_call_is_a_note(message):
    said = rules.read(message, "when", "", 799)
    assert "no_call" in said.asks and "return" not in said.asks


@pytest.mark.parametrize("message, ruled_out", [("evening slot not needed", "evening"), ("shaam ki zarurat nahi", "evening"), ("cancel the morning slot", "morning"), ("காலை தேவையில்லை", "morning")])
def test_a_time_turned_down_is_no_return(message, ruled_out):
    said = rules.read(message, "confirm", "", 799)
    assert ruled_out in said.not_slots and "return" not in said.asks and not said.slot


@pytest.mark.parametrize("message", ["online order cancel karo", "cancel my online order", "shoes nahi chahiye", "i dont want this", "i want nothing", "cancel it",
                                     "no discount, no order", "no refund? then cancel the order"])
def test_what_is_not_such_a_refusal(message):
    said = rules.read(message, "when", "", 799)
    assert "not_that" not in said.asks and "cod" not in said.asks, message
