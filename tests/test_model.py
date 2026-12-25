"""The AI reader with a pretended provider: what it sees, what counts, and what happens when it fails."""
import dataclasses
import json
import time
from datetime import date, datetime, timezone

import pytest

from app import clock, safety, store
from app.agent import model, rules, turn
from app.agent.types import Parcel, State
from app.config import settings
from tests.customer import Chat

EMPTY = {"reply": "none", "day": "none", "slot": "none", "not_days": [], "not_slots": [], "asks": [], "question": "none",
         "stop": False, "abusive": False, "off_topic": False}

PARCEL = Parcel(reason="CUSTOMER_NOT_REACHABLE")


LONG = "Hello there, please do come by again tomorrow evening, I will surely be at home then"      # long enough to ask the AI


def form(**values) -> dict:
    return EMPTY | values


def use(monkeypatch, **values) -> None:
    monkeypatch.setattr(model, "settings", dataclasses.replace(settings, **values))


@pytest.fixture
def ai(monkeypatch):
    """Switches the AI on. ai.answers is what it says next, ai.questions is what it was shown."""
    class Fake:
        answers, questions = [], []
    fake = Fake()
    fake.answers, fake.questions = [], []

    def ask(question, *_):
        fake.questions.append(question)
        answer = fake.answers.pop(0) if fake.answers else form()
        if isinstance(answer, Exception):
            raise answer
        if callable(answer):
            answer = answer()
        return answer if isinstance(answer, str) else json.dumps(answer), 1000, 100

    use(monkeypatch, anthropic_api_key="test", gemini_api_key="", model="claude-haiku-5-5")
    monkeypatch.setattr(model, "_ask", ask)
    monkeypatch.setattr(model, "_failures", 0)
    monkeypatch.setattr(model, "_rest_until", 0.0)
    return fake


def calls() -> list:
    with store.session() as db:
        return db.query(store.ModelCall).all()


def test_it_understands_what_the_rules_do_not(world, ai):
    chat = Chat(world, "CUSTOMER_NOT_REACHABLE", "en")
    ai.answers = [form(day="2026-12-22", slot="evening", asks=["deliver"])]
    chat.says("swing by on the morrow, not too early, once I am done with my work and rested", "Yes, correct")
    assert chat.booked == [("2026-12-22", "evening")]


def test_it_sees_no_name_number_or_address(world, ai):
    chat = Chat(world, "ADDRESS_ISSUE", "en")
    chat.says("I am Priya Raman, 9876543210. Flat 402, Lotus Heights, near City Mall, Pune 411021. Mail me at priya@example.com")
    [question] = ai.questions
    shown = question.partition("<message>")[2]
    for secret in ("Priya", "Raman", "9876543210", "402", "Lotus", "411021", "example.com"):
        assert secret not in shown
    assert "411021" not in question


@pytest.mark.parametrize("message, asked", [
    ("Tomorrow evening please", 0), ("haan ji", 0), ("STOP", 0), ("thanks", 1), ("woh toh bada mushkil hai bhai", 1), (LONG, 1)])
def test_it_is_asked_only_when_the_rules_found_nothing_or_the_message_is_long(world, ai, message, asked):
    Chat(world, "CUSTOMER_NOT_REACHABLE", "en").says(message)
    assert len(ai.questions) == asked


@pytest.mark.parametrize("answer", [
    ValueError("broken"), "no json", "{}", form(slot="midnight"), form(asks=["refund"]), form(stop="yes"), form(day=None)])
def test_a_useless_answer_leaves_it_to_the_rules(world, ai, answer):
    chat = Chat(world, "CUSTOMER_NOT_REACHABLE", "en")
    ai.answers = [answer]
    chat.says(LONG, "Yes, correct")
    assert chat.booked == [("2026-12-22", "evening")]
    assert [call.ok for call in calls()] == [False]


def test_a_slow_answer_is_not_waited_for(world, ai, monkeypatch):
    monkeypatch.setattr(model, "SECONDS", 0.2)          # instead of six
    chat = Chat(world, "CUSTOMER_NOT_REACHABLE", "en")
    ai.answers = [lambda: time.sleep(1) or form(day="2026-12-24")]
    started = time.monotonic()
    chat.says(LONG)
    assert time.monotonic() - started < 0.9
    chat.says("Yes, correct")
    assert chat.booked == [("2026-12-22", "evening")]


def test_after_two_failures_it_is_left_alone(world, ai):
    ai.answers = [ValueError(), ValueError()]
    for _ in range(3):
        model.available() and model.read("hello", State(), PARCEL)
    assert len(ai.questions) == 2


def test_the_daily_limit(world, ai, monkeypatch):
    use(monkeypatch, anthropic_api_key="test", model="claude-haiku-5-5", model_daily_limit_inr=1.0)
    with store.session() as db:
        db.add(store.ModelCall(model="x", cost_inr=0.7))
    assert not model.available("web") and model.available("eval")
    with store.session() as db:
        db.add(store.ModelCall(model="x", cost_inr=0.4))
    assert not model.available("eval")


def test_the_day_begins_at_midnight_in_india(world, ai, monkeypatch):
    use(monkeypatch, anthropic_api_key="test", model="claude-haiku-5-5", model_daily_limit_inr=1.0)
    now = [datetime(2026, 12, 23, 18, 20, tzinfo=timezone.utc)]                          # 23:50 on the 23rd in India
    monkeypatch.setattr(clock, "now", lambda: now[0])
    with store.session() as db:
        db.add(store.ModelCall(model="x", cost_inr=2.0))
    assert not model.available("eval")
    now[0] = datetime(2026, 12, 23, 20, 0, tzinfo=timezone.utc)                          # 01:30 on the 24th, still the 23rd in UTC
    assert model.available("eval")
    assert model._situation("x", State(), PARCEL).count("Today is Thursday, 2026-12-24, 01:30") == 1


def test_the_limit_per_minute(world, ai, monkeypatch):
    use(monkeypatch, anthropic_api_key="test", model="claude-haiku-5-5", model_calls_per_minute=10)
    for _ in range(6):
        model.read("hello", State(), PARCEL)
    assert not model.available("web") and model.available("eval")
    world.clock.sleep(61)
    assert model.available("web")


def test_simulated_customers_do_not_use_the_ai(world, ai):
    assert model.available("web") and not model.available("simulated")


def test_every_call_is_logged_with_its_cost(world, ai):
    model.read("hello", State(), PARCEL, None)
    [call] = calls()
    assert (call.input_tokens, call.output_tokens, call.ok) == (1000, 100, True)
    assert call.cost_inr == pytest.approx((1000 * 0.10 + 100 * 0.50) / 1e6 * 92.82)


# --- What counts when the two disagree ---------------------------------------------------------------------------

def both(message: str, expecting="confirm", **answer):
    return model.combine(rules.read(message, expecting), form(**answer))


@pytest.mark.parametrize("message", ["No, not that day", "ok but who is this?", "Yes if you give me 100 off", "I will think about it", "call me"])
def test_the_ai_alone_cannot_say_yes_against_the_rules(world, message):
    assert both(message, reply="yes").reply == ""


def test_a_yes_in_words_the_rules_do_not_know(world):
    assert both("that would be splendid", reply="yes").reply == "yes"


def test_a_yes_of_the_rules_falls_if_the_ai_sees_another_wish(world):
    assert both("Yes, correct", reply="none", day="2026-12-24").reply == ""
    assert both("Yes, correct", reply="none").reply == "yes"


def test_stop(world):
    assert both("STOP", expecting="when").stop
    assert both("enough of these texts, leave me be", expecting="when", stop=True).stop
    assert not both("not in the morning", expecting="when", stop=True, not_slots=["morning"]).stop


def test_only_days_that_we_showed(world):
    assert both("some day", expecting="when", day="2026-12-23").day == date(2026, 12, 23)
    for wrong in ("2026-12-01", "2027-12-23", "tomorrow", "2026-02-31"):
        assert both("some day", expecting="when", day=wrong).day is None


def test_the_address_always_comes_from_the_rules(world):
    said = both("Flat 402, Lotus Heights, near City Mall, Pune 411021", expecting="address")
    assert said.address.pincode == "411021" and "402" in said.address.line1 and "address" in said.asks


@pytest.mark.parametrize("message, kept", [("I already received the parcel", "received"), ("wrong size, I want a replacement", "exchange"),
                                           ("only Sunday, no other day works", "only_day"), ("Rs 100 less and I take it", "discount"),
                                           ("the rider was so rude to my mother", "rude"), ("he asked 50 rupees extra from me", "extra_money")])
def test_what_the_rules_saw_and_the_ai_has_no_word_for_is_kept(world, message, kept):
    assert kept in both(message, expecting="when").asks


def test_two_ways_to_pay_at_once_is_decided_by_the_rules(world):
    """The AI ticked both for "I will pay by gpay, drop the cash". The day named before that was for the cash."""
    said = both("छोड़ो, ATM दूर है। मैं अभी gpay से ही पे कर देती हूँ, कैश वाला हटा दो", asks=["prepaid", "cod"])
    assert {"prepaid", "forget_it"} <= said.asks and "cod" not in said.asks


def test_back_on_a_day_is_not_overruled(world):
    said = both("I will be back on 2 January", expecting="when", day="2026-12-22")
    assert said.earliest and said.day == date(2027, 1, 2)


def test_no_key_no_call(world, monkeypatch):
    use(monkeypatch, anthropic_api_key="", gemini_api_key="")
    assert not model.available()


def test_never_ordered_means_a_return_for_both_readers(world):
    """Said twice, it confirms the return. The AI only fills in "not ordered", so the wish is added for it."""
    assert "return" in both("I never placed this order", "return", asks=["not_ordered"], reply="no").asks


# --- English for the desk --------------------------------------------------------------------------------------

def test_the_desk_reads_a_chat_in_english(world, ai):
    """Our own sentences cost nothing. What the customer wrote is translated once, without private details."""
    chat = Chat(world, "ADDRESS_ISSUE", "ta")
    chat.says("என் பெயர் பிரியா, பிளாட் 402, லோட்டஸ் ஹைட்ஸ், 411021, 9876543210", "நன்றி")
    ai.questions.clear()
    ai.answers = [{"english": ["My name is [hidden], [hidden]", "Thank you"]}]
    assert turn.in_english(chat.id) and turn.in_english(chat.id)
    [question] = ai.questions
    assert "9876543210" not in question and "402" not in question and "411021" not in question
    with store.session() as db:
        messages = db.query(store.Message).filter_by(conversation_id=chat.id).order_by(store.Message.id).all()
        assert [m.why["english"] for m in messages if m.sender == "customer"] == ["My name is [hidden], [hidden]", "Thank you"]
        ours = [m.why["english"] for m in messages if m.sender == "agent"]
        assert ours[0].replace("₹", "").isascii() and all(ours)


def test_a_reply_written_in_english_comes_back_in_their_language(world, ai):
    chat = Chat(world, "CUSTOMER_NOT_REACHABLE", "hi", customer_name="Priya Sharma")
    chat.says("कल शाम को भेज दो")
    before = chat.writes, chat.row.status
    ai.answers = [{"translation": "राइडर 24 तारीख को आएगा।"}, {"translation": "राइडर 25 तारीख को आएगा।"}]
    assert turn.in_their_language(chat.id, "The rider will come on the 24th.") == "राइडर 24 तारीख को आएगा।"
    assert turn.in_their_language(chat.id, "The rider will come on the 24th.") is None       # another day than the person wrote
    assert (chat.writes, chat.row.status) == before                                          # nothing was sent


@pytest.mark.parametrize("text, problem", [
    ("We will refund you today.", safety.MoneyPromise), ("Hello Priya, please wait.", safety.Private), ("Call me on 9876543210.", safety.Private)])
def test_what_the_desk_may_not_have_translated(world, ai, text, problem):
    chat = Chat(world, "CUSTOMER_NOT_REACHABLE", "hi", customer_name="Priya Sharma")
    ai.questions.clear()
    with pytest.raises(problem):
        turn.in_their_language(chat.id, text)
    assert ai.questions == []


def test_no_english_when_the_ai_is_away_or_answers_badly(world, ai):
    chat = Chat(world, "CUSTOMER_NOT_REACHABLE", "hi")
    chat.says("कल शाम को भेज दो")
    ai.answers = [{"english": []}, TimeoutError()]
    assert not turn.in_english(chat.id) and not turn.in_english(chat.id)
    assert len(calls()) >= 2
