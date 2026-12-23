import dataclasses
import re
import xml.dom.minidom
from datetime import datetime
from urllib.parse import parse_qsl

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import clock, store
from app.agent import turn
from app.api import voice
from app.config import settings
from app.voice import flow, script, twilio
from tests.test_followup import calls, make_chat

pytestmark = pytest.mark.usefixtures("database")

app = FastAPI()
app.include_router(voice.router)
client = TestClient(app)


@pytest.fixture
def pressed(monkeypatch):
    seen = {"result": "booked", "calls": []}

    def press(conversation_id, digit, offers):
        seen["calls"].append((digit, offers))
        return seen["result"]

    monkeypatch.setattr(turn, "press", press)
    return seen


@pytest.fixture
def twilio_on(monkeypatch):
    on = dataclasses.replace(settings, twilio_account_sid="AC1", twilio_auth_token="12345",
                             twilio_from="+15005550006", public_url="https://demo.example")
    monkeypatch.setattr(twilio, "settings", on)
    monkeypatch.setattr(voice, "settings", on)
    placed = []
    monkeypatch.setattr(twilio, "place_call", lambda call_id, phone: placed.append(phone) or "CA1")
    return placed


def ringing_call(chat_id, **more):
    with store.session() as db:
        call = store.Call(conversation_id=chat_id, carrier="browser", created_at=clock.now(), **more)
        db.add(call)
    return call.id


def press(call_id, digit):
    return client.post(f"/api/voice/{call_id}/press", json={"digit": digit}).json()


def words(reply):
    return " ".join(line["text"] for line in reply["lines"])


def answered(channel="web", **kwargs):
    call_id = ringing_call(make_chat(channel, **kwargs))
    assert client.post(f"/api/voice/{call_id}/answer").status_code == 200
    return call_id


def test_every_line_exists_in_all_languages_and_says_no_money_or_hours():
    assert set(script.LINES["en"]) == set(script.LINES["hi"]) == set(script.LINES["ta"])
    native = {"hi": r"[ऀ-ॿ]", "ta": r"[஀-௿]"}
    for language, lines in script.LINES.items():
        for key, text in lines.items():
            if language in native and key != "key_slot":
                assert re.search(native[language], text), (language, key)
            assert not re.search(r"discount|refund|o'clock|\d ?(am|pm)\b|!|—", text, re.I), (language, key)
    assert script.voice_language("hinglish") == "hi"


def test_dates_are_spoken_with_the_right_weekday():
    offer = {"date": "2026-12-22", "slot": "evening"}
    assert script.when(offer, "en") == "Tuesday, 22 December, evening"
    assert script.when(offer, "hi") == "मंगलवार, 22 दिसंबर, शाम"
    assert script.when(offer, "ta") == "செவ்வாய்க்கிழமை, டிசம்பர் 22, மாலை"


def test_answer_reads_the_menu_in_the_customers_language(fake_clock):
    chat = make_chat()
    with store.session() as db:
        db.get(store.Conversation, chat).language = "hinglish"
    reply = client.post(f"/api/voice/{ringing_call(chat)}/answer").json()
    assert {line["lang"] for line in reply["lines"]} == {"hi-IN"}
    assert [key["digit"] for key in reply["keys"]] == ["1", "2", "3", "9"]
    assert "Acme" in words(reply)


def test_offer_stays_the_same_after_midnight(fake_clock, pressed):
    fake_clock.time = datetime(2026, 12, 21, 23, 59, tzinfo=clock.IST)
    call_id = answered()
    fake_clock.sleep(120)
    reply = press(call_id, "1")
    assert pressed["calls"][0][1][0] == {"date": "2026-12-22", "slot": "morning"}
    assert "Tuesday, 22 December, morning" in words(reply) and reply["ended"]


@pytest.mark.parametrize("result", ["booked", "confirming", "desk", "opted_out", "unknown", "something new"])
def test_booked_is_said_only_when_booked(fake_clock, pressed, result):
    pressed["result"] = result
    said = words(press(answered(), "1"))
    assert ("is booked" in said) == (result == "booked")
    if result == "confirming":
        assert "once it is confirmed" in said


def test_error_from_the_agent_claims_nothing(fake_clock, monkeypatch):
    def broken(*_):
        raise RuntimeError

    monkeypatch.setattr(turn, "press", broken)
    assert "could not confirm" in words(press(answered(), "2"))


@pytest.mark.parametrize("wrong", ["7", ""])
def test_wrong_key_or_silence_repeats_once_then_goodbye(fake_clock, pressed, wrong):
    call_id = answered()
    first = press(call_id, wrong)
    assert not first["ended"] and "Press 3" in words(first)
    second = press(call_id, wrong)
    assert second["ended"] and "Goodbye" in words(second)
    assert pressed["calls"] == [] and calls() == [("browser", "done")]


def test_second_press_after_the_call_ended_is_refused(fake_clock, pressed):
    call_id = answered()
    press(call_id, "1")
    assert client.post(f"/api/voice/{call_id}/press", json={"digit": "1"}).status_code == 409
    assert len(pressed["calls"]) == 1


def test_keys_do_nothing_after_takeover_except_stop(fake_clock, pressed):
    for digit, reached_agent in (("1", 0), ("9", 1)):
        call_id = answered(awb="A" + digit)
        with store.session() as db:
            db.get(store.Conversation, db.get(store.Call, call_id).conversation_id).human = True
        press(call_id, digit)
        assert len(pressed["calls"]) == reached_agent


def test_decline_is_missed(fake_clock):
    call_id = ringing_call(make_chat())
    assert client.post(f"/api/voice/{call_id}/hangup").json() == {"ended": True}
    assert calls() == [("browser", "missed")]
    with pytest.raises(flow.CallOver):
        flow.answer(call_id)


def test_signature_matches_twilios_own_example():
    # From twilio-python tests/unit/test_request_validator.py, token "12345".
    params = [("CallSid", "CA1234567890ABCDE"), ("Digits", "1234"), ("From", "+14158675309"),
              ("To", "+18005551212"), ("Caller", "+14158675309")]
    url = "https://mycompany.com/myapp.php?foo=1&bar=2"
    assert twilio.signature(url, params, "12345") == "RSOYDt4T1cUTdK1PDd93/VVr8B8="


def test_webhooks_accept_only_signed_requests(fake_clock, pressed, twilio_on):
    call_id = ringing_call(make_chat())

    def post(step, fields, sign=True):
        url = f"https://demo.example/api/voice/twilio/{call_id}/{step}"
        header = twilio.signature(url, list(fields.items()), "12345" if sign else "wrong")
        return client.post(f"/api/voice/twilio/{call_id}/{step}", data=fields,
                           headers={"X-Twilio-Signature": header})

    assert post("menu", {"CallSid": "CA1"}, sign=False).status_code == 403
    assert client.post(f"/api/voice/twilio/{call_id}/key", data={"Digits": "1"}).status_code == 403
    menu = post("menu", {"CallSid": "CA1"})
    assert "<Gather" in menu.text and 'actionOnEmptyResult="true"' in menu.text
    xml.dom.minidom.parseString(menu.text.encode())
    again = post("key", {"CallSid": "CA1", "Digits": ""})
    assert "did not get that" in again.text
    booked = post("key", {"CallSid": "CA1", "Digits": "1"})
    assert "is booked" in booked.text and "<Hangup/>" in booked.text
    assert post("status", {"CallStatus": "completed"}).status_code == 204
    assert calls() == [("browser", "done")]


def test_place_call_sends_our_urls_and_never_repeats_the_number_in_errors(monkeypatch, twilio_on):
    monkeypatch.undo()  # drop the fake place_call, keep nothing else
    on = dataclasses.replace(settings, twilio_account_sid="AC1", twilio_auth_token="x", twilio_from="+15005550006",
                             public_url="https://demo.example")
    monkeypatch.setattr(twilio, "settings", on)
    seen = {}

    def handler(request):
        seen.update(parse_qsl(request.content.decode()))
        return httpx.Response(201, json={"sid": "CA9"})

    assert twilio.place_call("c1", "+919876543210", transport=httpx.MockTransport(handler)) == "CA9"
    assert seen["Url"] == "https://demo.example/api/voice/twilio/c1/menu"
    refused = httpx.MockTransport(lambda request: httpx.Response(400, json={"message": "+919876543210 bad"}))
    with pytest.raises(twilio.CallFailed) as failure:
        twilio.place_call("c1", "+919876543210", transport=refused)
    assert "98765" not in str(failure.value)


def ring(chat, phone="98765 43210", consent=True):
    return client.post("/api/voice/ring-me", json={"conversation_id": chat, "phone": phone, "consent": consent})


def test_ring_me_is_off_without_twilio():
    assert client.get("/api/voice/status").json() == {"real_calls": False}
    reply = ring("x")
    assert reply.status_code == 409 and "browser" in reply.json()["detail"]


def test_ring_me_needs_consent_and_an_indian_mobile(fake_clock, twilio_on):
    chat = make_chat()
    assert client.get("/api/voice/status").json() == {"real_calls": True}
    assert ring(chat, consent=False).status_code == 400
    for bad in ("12345", "5876543210", "+1 415 867 5309", "98765432100"):
        assert ring(chat, bad).status_code == 400
    assert twilio_on == []
    assert ring(chat, "+91-98765-43210").status_code == 200
    assert twilio_on == ["+919876543210"]
    with store.session() as db:
        saved = [c.offer for c in db.query(store.Call)] + [e.detail for e in db.query(store.Event)]
    assert "9876543210" not in str(saved)


def test_ring_me_caps_per_number_and_per_day(fake_clock, twilio_on):
    chat = make_chat()
    assert ring(chat).status_code == 200
    assert ring(chat, "09876543210").status_code == 429
    fake_clock.sleep(3600)
    assert ring(chat).status_code == 200
    for n in range(8):
        assert ring(chat, f"900000000{n}").status_code == 200
    assert ring(chat, "9111111111").status_code == 429
    assert len(twilio_on) == 10
    fake_clock.sleep(86400)
    assert ring(chat, "9111111111").status_code == 200


def test_stop_on_a_real_call_blocks_that_number(fake_clock, pressed, twilio_on):
    call_id = ring(make_chat()).json()["call_id"]
    flow.answer(call_id)
    flow.press(call_id, "9")
    assert ring(make_chat(awb="A2")).status_code == 409
