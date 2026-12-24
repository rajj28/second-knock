"""Simulated customers, so that a visitor finds a working pilot and not an empty console. On only with SIMULATE=1.

Every parcel under our own key is made up, so nobody real could ever answer. Here the client's own sample chats
(evals/samples.jsonl) answer instead, a few minutes after our message. Everything else is the real thing: the failed
delivery is created in the courier's sandbox, comes in by webhook or poll, and every booking is a real write to it.
The chats are marked "simulated" in the console. They show that the system runs. They do not show how customers behave.
"""
import json
import logging
import random
from collections import defaultdict
from datetime import timedelta
from functools import cache
from pathlib import Path

from sqlalchemy import select

from app import clock, followup, intake, store
from app.agent import turn
from app.config import settings
from app.store import Call, Conversation, Message, Ndr
from app.tms import client as tms
from app.voice import flow

log = logging.getLogger(__name__)
SAMPLES = Path(__file__).resolve().parents[1] / "evals" / "samples.jsonl"
NAMES = ["Aarav Mehta", "Diya Nair", "Kabir Khanna", "Meera Iyer", "Rohan Das", "Sana Sheikh", "Vikram Rao", "Anitha Selvam", "Neha Joshi", "Imran Ali"]
REASONS = {"CUSTOMER_NOT_REACHABLE": 38, "ADDRESS_ISSUE": 23, "FUTURE_DELIVERY_REQUESTED": 14, "CUSTOMER_REFUSED": 13, "COD_NOT_READY": 12}  # as in the 2,000 rows
THANKS = {"en": "Okay, thank you", "hinglish": "Theek hai, thank you", "hi": "ठीक है, धन्यवाद", "ta": "சரி, நன்றி"}
# Their answer to a question that the sample chat does not cover.
YES = {"en": "Yes, that is right", "hinglish": "Haan, sahi hai", "hi": "हाँ, सही है", "ta": "ஆமா, சரி"}
TOMORROW = {"en": "Tomorrow evening please", "hinglish": "Kal shaam ko bhej do", "hi": "कल शाम को भेज दीजिए", "ta": "நாளை சாயங்காலம் அனுப்புங்க"}
ANSWERS = {"when": TOMORROW, "confirm": YES, "return": YES}
WATCHED = timedelta(days=2)
FILL_UP_TO = 20                     # a new installation gets its first parcels quickly, then one now and then
NOW_AND_THEN = timedelta(minutes=25)


def new_failure() -> None:
    """One more failed delivery in the sandbox. It reaches us the same way as any other."""
    tenant_id = intake.our_tenant()
    if not (settings.simulate and tenant_id) or followup.quiet_now():
        return
    with store.session() as db:
        started = db.scalars(select(Conversation.created_at).where(Conversation.channel == "simulated")).all()
    if len(started) >= FILL_UP_TO and clock.now() - max(started) < NOW_AND_THEN:
        return
    reason = random.choices(list(REASONS), list(REASONS.values()))[0]
    tms.client_for(tenant_id).create_test_ndr(reason, random.choice(["en", "hi", "hi", "ta"]), random.choice(NAMES))


def answer() -> None:
    """Let every customer whose time has come write their next message or pick up the phone."""
    if not settings.simulate:
        return
    with store.session() as db:
        chats = db.execute(select(Conversation, Ndr).join(Ndr, Ndr.id == Conversation.ndr_id).where(
            Conversation.channel == "simulated", Conversation.status != "opted_out", Conversation.created_at >= clock.now() - WATCHED)).all()
        said = defaultdict(list)            # all chats in one query: most are finished and need nothing
        for one, sender, at in db.execute(select(Message.conversation_id, Message.sender, Message.at).where(
                Message.conversation_id.in_([chat.id for chat, _ in chats])).order_by(Message.id)):
            said[one].append((sender, at))
        calls = db.scalars(select(Call.id).join(Conversation).where(
            Conversation.channel == "simulated", Call.status.in_(("ringing", "answered")))).all()
    for work, about in [(_write, (chat, ndr, said[chat.id])) for chat, ndr in chats] + [(_phone, (call_id,)) for call_id in calls]:
        try:
            work(*about)
        except Exception as error:              # one broken chat must not silence the others
            log.warning("simulated customer: %s", type(error).__name__)


def _write(chat: Conversation, ndr: Ndr, said: list[tuple]) -> None:
    """Their next message, if it is their turn and its time has come. `said`: who wrote each message so far, and when."""
    if not said or said[-1][0] == "customer":
        return
    last, at = said[-1]
    lines = _lines(ndr)
    written = sum(sender == "customer" for sender, _ in said)
    waited = (clock.now() - at).total_seconds()
    if chat.human:
        if last == "desk" and waited > 30:
            turn.receive(chat.id, THANKS[chat.language])
    elif written < len(lines) and waited > _between(20, 400 if not written else 60, chat.awb, written):
        turn.receive(chat.id, lines[written])
    elif chat.status == "waiting" and lines and len(lines) <= written < len(lines) + 3 and waited > _between(20, 90, chat.awb, written):
        answer_to_it = ANSWERS.get(chat.state.get("asked"))
        if answer_to_it and _between(1, 10, chat.awb, "stays") <= 7:        # the others stop answering here and get the reminder
            turn.receive(chat.id, answer_to_it[chat.language])


def _phone(call_id: str) -> None:
    with store.session() as db:
        call = db.get(Call, call_id)
        awb = db.get(Conversation, call.conversation_id).awb
    rung = (clock.now() - call.created_at).total_seconds()
    if call.status == "answered" and rung > 45:
        flow.press(call_id, "1")
    elif call.status == "ringing" and rung > 15 and _between(1, 100, awb, "phone") <= 40:   # four in ten pick up
        flow.answer(call_id)
    elif call.status == "ringing" and rung > 40:
        flow.hang_up(call_id)


# --- What a customer says: always the same for the same parcel, also after a restart ---------------------------------

@cache
def _samples() -> dict[tuple, list[dict]]:
    found = defaultdict(list)
    for line in SAMPLES.read_text(encoding="utf-8").splitlines():
        sample = json.loads(line)
        if sample["gold"]["action"] == "opt_out" and _between(1, 3, sample["conversation_id"]) > 1:
            continue        # one STOP in twenty samples is close to the limit at which our pilot pauses itself
        found[sample["reason_code"], sample["language"]].append(sample)
    return found


def _lines(ndr: Ndr) -> list[str]:
    """The sample chat that this customer plays. An empty one never writes."""
    tamil = ndr.preferred_language == "ta" or not ndr.preferred_language and ndr.city in ("Chennai", "Coimbatore")
    language = "ta" if tamil else "en" if ndr.preferred_language == "en" else ("hi", "hinglish")[_between(0, 1, ndr.awb, "language")]
    fitting = _samples()[ndr.reason, language]
    fitting = [sample for sample in fitting if sample["city"] == ndr.city] or fitting       # an address in their own city
    return fitting[_between(0, len(fitting) - 1, ndr.awb, "chat")]["customer_turns"] if fitting else []


def _between(low: int, high: int, *about) -> int:
    return random.Random("/".join(map(str, about))).randint(low, high)
