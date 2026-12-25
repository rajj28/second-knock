"""Greetings, excuses and stories around an answer change nothing about the answer."""
from datetime import date

import pytest

from app.agent import rules


@pytest.mark.parametrize("message", [
    "happy new year, tomorrow evening", "good morning, tomorrow evening", "tomorrow evening god bless you", "no hurry, tomorrow evening",
    "tomorrow evening, sorry i was in a meeting", "sorry i was busy tomorrow evening", "dont worry, tomorrow evening", "tomorrow evening no problem",
    "namaste kal shaam ko, koi dikkat nahi", "kal shaam ko, main bahut pareshan hu", "नमस्ते कल शाम को", "naalaiku evening naan busy ah irundhen",
    "naalaiku evening, pongal vaazhthukkal", "நாளைக்கு சாயந்திரம், பொங்கல் வாழ்த்துக்கள்"])
def test_the_day_and_the_time_stay(message, fake_clock):
    said = rules.read(message, "when", "", 799)
    assert (said.day, said.slot) == (date(2026, 12, 22), "evening")


@pytest.mark.parametrize("beside", ["the lift is not working", "gate is closed", "its for my mother", "please hurry", "barish ho rahi hai", "मैं बहुत परेशान हूं"])
def test_a_sentence_beside_an_address_is_not_part_of_it(beside):
    for message in (f"{beside}, Flat 5, Rose Villa, Pune 411021", f"Flat 5, Rose Villa, Pune 411021 {beside}"):
        address = rules.read(message, "address", "", 799).address
        assert (address.line1, address.pincode, address.landmark) == ("Flat 5, Rose Villa", "411021", "")


def test_waiting_for_two_days_is_no_day_and_takes_no_pincode(fake_clock):
    said = rules.read("Flat 5, Rose Villa, Pune 411021 2 din se wait kar raha hu", "address", "", 799)
    assert said.address.pincode == "411021" and not said.day


@pytest.mark.parametrize("message", ["i have no change", "chutta nahi hai", "chillarai illa", "சில்லறை இல்ல"])
def test_no_coins_is_a_question_about_coins(message):
    said = rules.read(message, "when", "", 799)
    assert said.question == "change" and said.reply != "yes" and "return" not in said.asks


@pytest.mark.parametrize("message", ["no problem", "no change", "koi dikkat nahi", "prachanai illa", "பிரச்சனை இல்ல"])
def test_no_problem_to_a_card_is_a_yes(message):
    assert rules.read(message, "confirm", "", 799).reply == "yes"


@pytest.mark.parametrize("message", ["no change it", "no change the day"])
def test_no_and_change_it_is_no_yes(message):
    assert rules.read(message, "confirm", "", 799).reply != "yes"


@pytest.mark.parametrize("message", ["good morning nahi chahiye", "good morning vendam", "good evening i dont want it"])
def test_a_greeting_does_not_swallow_a_refusal(message):
    said = rules.read(message, "when", "", 799)
    assert "return" in said.asks and not said.slot


def test_where_the_customer_is_now_is_no_landmark():
    said = rules.read("naan hospital la irukken, aama", "confirm", "", 799)
    assert said.reply == "yes" and not any(vars(said.address).values())
