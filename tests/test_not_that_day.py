"""One day is refused. That is no return, and it is certainly no wish for that very day."""
from datetime import date

import pytest

from app.agent import rules

TUESDAY = date(2026, 12, 22)


def read(message, expecting="confirm"):
    return rules.read(message, expecting, "", 799)


@pytest.mark.parametrize("message", [
    "dont send the rider on tuesday", "please dont send anyone tomorrow", "tomorrow dont send your guy", "dont send the delivery boy tomorrow please", "no need to send anyone tomorrow",
    "on 22 dont come", "someone cant come on 22, i am out", "dont let the delivery boy come tomorrow", "kal rider mat bhejna", "kal kisi ko mat bhejna", "kal rider na bheje",
    "mat bhejna delivery wale ko kal", "कल किसी को मत भेजना", "நாளைக்கு யாரையும் அனுப்பாதீங்க", "naalaikku rider anuppathinga", "tuesday yaaraiyum anuppa vendam",
    "cancel tomorrow's delivery", "cancel the delivery on tuesday", "postpone tomorrow", "hold tomorrow's delivery", "no delivery on tuesday please", "any day but tuesday", "tomorrow is bad for me",
    "i wont take it tomorrow", "kal ki delivery cancel karo", "kal rehne do", "कल की डिलीवरी कैंसिल करो", "कल रहने दो", "நாளைக்கு டெலிவரி வேண்டாம்", "நாளைக்கு புக் பண்ணாதீங்க",
    "naalaikku delivery vendam", "naalaikku podathinga", "naalaikku book pannathinga", "kal ghar pe koi nahi", "tomorrow nobody is there",
])
@pytest.mark.parametrize("expecting", ["confirm", "when"])
def test_a_refused_day(fake_clock, message, expecting):
    said = read(message, expecting)
    assert said.not_days == {TUESDAY} and not said.day
    assert "return" not in said.asks and said.reply != "yes" and not said.stop and not said.abusive


@pytest.mark.parametrize("message", [
    "cancel the order", "cancel it, dont come tomorrow", "kal mat aana, cancel karo", "cancel by tomorrow", "kal tak cancel kar do", "since monday i am saying cancel it",
    "i told you on monday to cancel it", "kal se bol raha hu cancel karo", "cancel tomorrow's delivery and return the parcel", "i wont take it", "delivery vendam",
    "मंगलवार से बोल रहा हूं कैंसिल करो",
])
def test_a_real_cancellation_stays_one(fake_clock, message):
    assert "return" in read(message).asks


@pytest.mark.parametrize("message, day", [
    ("dont send anyone tuesday, thursday is fine", date(2026, 12, 24)), ("kal rider na bheje, parso bheje", date(2026, 12, 23)), ("please send your guy on 23", date(2026, 12, 23)),
    ("haan na bhej do kal", TUESDAY), ("subah se bol raha hu kal aana", TUESDAY),
])
def test_the_day_they_do_want(fake_clock, message, day):
    assert read(message).day == day


@pytest.mark.parametrize("message", ["dont send anyone", "dont send anyone now, i will tell on tuesday", "kisi ko mat bhejna abhi, kal bataunga", "yaaraiyum anuppathinga, naalaikku solren"])
def test_nobody_at_all_for_now(fake_clock, message):
    said = read(message)
    assert "no_visit" in said.asks and not said.day and not said.not_days


def test_koi_nahi_alone_is_never_mind():
    assert read("koi nahi").reply == "yes" and read("ghar pe koi nahi").reply != "yes"


def test_podathinga_is_no_abuse():
    assert read("poda").abusive and not read("naalaikku podathinga").abusive


@pytest.mark.parametrize("message, back", [
    ("haan kal cancel kar do", True), ("yes cancel tomorrow", True), ("ok cancel", True), ("ஆமா நாளைக்கு கேன்சல் பண்ணுங்க", True),
    ("yes but dont cancel", False), ("yes cancel tomorrow and come thursday", False), ("ok cancel nahi karna", False), ("yes i will not cancel it", False),
    ("yes cancelled by mistake, send it", False), ("ok why did you cancel", False), ("cancel tomorrow", False),
])
def test_cancel_with_a_yes_to_the_return_question(fake_clock, message, back):
    said = read(message, "return")
    assert ("return" in said.asks and said.reply == "yes") == back
