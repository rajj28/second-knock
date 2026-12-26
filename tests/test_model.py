"""The AI reader with a pretended provider: what it sees, what counts, and what happens when it fails."""
import dataclasses
import json
import time
from datetime import date, datetime, timezone

import httpx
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
    fake.answers, fake.questions, fake.asked = [], [], []

    def ask(name, question, *_):
        fake.questions.append(question)
        fake.asked.append(name)
        answer = fake.answers.pop(0) if fake.answers else form()
        if isinstance(answer, Exception):
            raise answer
        if callable(answer):
            answer = answer()
        return answer if isinstance(answer, str) else json.dumps(answer), 1000, 100

    use(monkeypatch, anthropic_api_key="test", gemini_api_key="", model="claude-haiku-5-5")
    monkeypatch.setattr(model, "_ask", ask)
    monkeypatch.setattr(model, "_failures", {})
    monkeypatch.setattr(model, "_rest_until", {})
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
    ("haan ji", 0), ("STOP", 0), ("Yes, correct", 0), ("Tomorrow evening please", 1), ("thanks", 1), ("woh toh bada mushkil hai bhai", 1), (LONG, 1)])
def test_a_plain_yes_or_stop_does_not_wait_for_the_ai(world, ai, message, asked):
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


def two_models(monkeypatch, **values) -> None:
    use(monkeypatch, sarvam_api_key="test", gemini_api_key="test", model="gemma4", model_backup="gemini-3.5-flash-lite", **values)


def test_the_second_model_answers_when_the_first_one_fails(world, ai, monkeypatch):
    two_models(monkeypatch)
    ai.answers = [ValueError(), form(slot="evening")]
    assert model.read("hello", State(), PARCEL)["slot"] == "evening"
    assert ai.asked == ["gemma4", "gemini-3.5-flash-lite"]
    assert [(call.model, call.ok) for call in calls()] == [("gemma4", False), ("gemini-3.5-flash-lite", True)]


def test_a_model_that_keeps_failing_rests_and_the_other_goes_on(world, ai, monkeypatch):
    two_models(monkeypatch)
    ai.answers = [ValueError(), form(), ValueError(), form()]
    for _ in range(3):
        assert model.read("hello", State(), PARCEL)
    assert ai.asked[4:] == ["gemini-3.5-flash-lite"]


def test_no_calls_left_for_the_first_model(world, ai, monkeypatch):
    two_models(monkeypatch, model_calls_per_minute=2)
    for _ in range(3):
        model.read("hello", State(), PARCEL, channel="eval")
    assert ai.asked == ["gemma4", "gemma4", "gemini-3.5-flash-lite"]


def test_both_fail_and_the_rules_go_on_alone(world, ai, monkeypatch):
    two_models(monkeypatch)
    ai.answers = [ValueError(), ValueError()]
    assert model.read("hello", State(), PARCEL) is None


def test_a_model_without_a_key_is_never_asked(world, monkeypatch):
    use(monkeypatch, sarvam_api_key="", gemini_api_key="test", model="gemma4", model_backup="gemini-3.5-flash-lite")
    assert model.available("eval") == ["gemini-3.5-flash-lite"]


def sarvam_says(monkeypatch, finish_reason: str = "stop") -> list[httpx.Request]:
    """Sarvam answers with a form. Returns the requests it got."""
    asked = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(form(slot="morning"))}, "finish_reason": finish_reason}],
                                         "usage": {"prompt_tokens": 1000, "completion_tokens": 100}})

    use(monkeypatch, sarvam_api_key="test", gemini_api_key="", anthropic_api_key="", model="gemma4", model_backup="")
    monkeypatch.setattr(model, "_clients", {"sarvam": httpx.Client(transport=httpx.MockTransport(answer))})
    monkeypatch.setattr(model, "_failures", {})
    monkeypatch.setattr(model, "_rest_until", {})
    return asked


def test_a_model_at_sarvam(world, monkeypatch):
    asked = sarvam_says(monkeypatch)
    assert model.read("early please", State(), PARCEL)["slot"] == "morning"
    body = json.loads(asked[0].content)
    assert body["model"] == "gemma4" and "early please" in body["messages"][1]["content"]
    assert body["response_format"]["json_schema"]["schema"] == model.FORM
    assert calls()[0].cost_inr == pytest.approx((1000 * 35 + 100 * 90) / 1e6)


def test_half_an_answer_is_no_answer(world, monkeypatch):
    sarvam_says(monkeypatch, finish_reason="length")
    assert model.read("early please", State(), PARCEL) is None


def test_an_insult_is_no_opt_out(world):
    assert not both("chup raho yaar", stop=True, abusive=True).stop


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
    assert both("Yes, correct", reply="none", asks=["discount"]).reply == ""
    assert both("Yes, correct", reply="none", not_slots=["evening"]).reply == ""
    assert both("Yes, correct", reply="none").reply == "yes"
    assert both("Yes, send it, my flatmate will take it", reply="none", asks=["deliver", "someone_else"]).reply == "yes"


def test_a_yes_with_another_day_books_nothing(world, ai):
    chat = Chat(world, "CUSTOMER_NOT_REACHABLE", "en")
    chat.says("Tomorrow evening please")
    ai.answers = [form(day="2026-12-24", asks=["deliver"])]
    answer = chat.says("Yes, correct, that is what I would like, and thank you very much for asking me again so kindly")
    assert not chat.booked and "24 Dec" in answer


def fills(message: str, asked: str = "when", **answer):
    """What a short message says once the AI has read it too. The card shows 22 December, evening."""
    return model.fill_gaps(rules.read(message, asked), form(**answer), State(asked=asked, day="2026-12-22", slot="evening"))


def test_on_a_short_message_the_ai_fills_gaps(world):
    said = fills("Wednesday, once college is over", slot="evening", asks=["call_first"], question="open_box")
    assert (said.day, said.slot, said.question) == (date(2026, 12, 23), "evening", "open_box") and "call_first" in said.asks
    assert fills("k cool send him", "confirm", reply="yes", day="2026-12-22", slot="evening").reply == "yes"


def test_on_a_short_message_the_rules_keep_what_they_found(world):
    said = fills("Wednesday morning", day="2026-12-24", slot="evening")
    assert (said.day, said.slot) == (date(2026, 12, 23), "morning")
    assert fills("send it back", day="2026-12-24", asks=["deliver"]).day is None
    assert fills("ok but who is this?", "confirm", reply="yes").reply == ""
    assert fills("give it to my neighbour", "confirm", day="2026-12-22", slot="evening").day is None          # it only repeats our card


def test_after_a_booking_the_ai_adds_no_wish(world):
    said = fills("see you then", "", reply="yes", day="2026-12-24", asks=["later", "desk"])
    assert not said.day and not said.reply and not said.asks & {"later", "desk"}


def test_money_back_for_the_delay_is_no_return(world):
    said = fills("give back some money for the delay", asks=["discount"])
    assert "discount" in said.asks and "return" not in said.asks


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


def merged(message: str, asked: str = "when", **answer):
    """A long message, where the AI leads. The card shows 22 December, evening."""
    return model.combine(rules.read(message, asked), form(**answer), message, State(asked=asked, day="2026-12-22", slot="evening"))


def test_our_own_dates_beat_the_ones_of_the_ai(world):
    assert merged("please send it on Monday the 4th", day="2026-12-28").day == date(2027, 1, 4)
    assert merged("send it on christmas, all of us are at home then", day="2026-12-22").day == date(2026, 12, 25)
    assert merged("whenever he likes, I am always there", day="2026-12-22").day is None              # no word for tomorrow
    assert merged("can he come right now, I am at the door", day="2026-12-21").day == date(2026, 12, 21)
    assert merged("kal koi nahi aaya, main ghar pe tha", day="2026-12-22", asks=["nobody_came"]).day is None      # kal: yesterday


def test_a_wanted_day_is_no_return(world):
    said = merged("bring it by Wednesday or cancel it, I travel on Thursday", day="2026-12-23", asks=["return"])
    assert said.day == date(2026, 12, 23) and "return" not in said.asks


def test_the_rules_add_the_time_the_ai_left_out(world):
    assert merged("Wednesday sometime after five please", day="2026-12-23").slot == "evening"
    assert not merged("we are back Tuesday night, so Wednesday is the earliest", day="2026-12-23").slot


def test_a_yes_to_the_card_with_a_question_beside_it(world):
    card = {"day": "2026-12-22", "slot": "evening", "asks": ["deliver"]}
    assert merged("fine, send him tomorrow evening, only check he carries change", "confirm", question="change", **card).reply == "yes"
    assert merged("will he really come tomorrow evening", "confirm", question="when", **card).reply == ""
    assert merged("send him tomorrow evening if my wife is home", "confirm", **card).reply == ""


def test_a_stranger_sends_nothing_back(world):
    said = merged("you are messaging the wrong person, I got this sim only last month and I dont know who ordered that", asks=["wrong_number", "not_ordered"])
    assert "wrong_number" in said.asks and not said.asks & {"return", "not_ordered"}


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
