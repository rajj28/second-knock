"""What happens on a call: answer, key press, hang up. The same steps for the browser phone and Twilio."""
import logging
import threading

from sqlalchemy import select

from app import clock, store
from app.agent import turn
from app.agent.calendar import next_slots
from app.voice import sarvam, script

log = logging.getLogger(__name__)
_lock = threading.Lock()  # a key pressed twice at once must reach turn.press only once


class CallOver(Exception):
    """The call does not exist or cannot be used any more."""


def _end(db, call, chat, status: str) -> None:
    call.status, call.ended_at = status, clock.now()
    store.log_event(db, chat.tenant_id, chat.awb, "CALL_ENDED", chat.id, status=status, pressed=call.pressed)


def _load(db, call_id: str):
    call = db.get(store.Call, call_id)
    if not call or call.status not in ("ringing", "answered"):
        raise CallOver("This call has already ended.")
    return call, db.get(store.Conversation, call.conversation_id)


def _opening(brand: str, offers: list[dict], language: str) -> list[dict]:
    return [script.say("intro", language, brand=brand), script.say("failed", language)] + script.menu(offers, language)


def record_ahead(brand: str, language: str) -> None:
    """Starts the recordings while the phone rings, so that nobody waits for the voice after picking up."""
    offers, language = next_slots(2), script.voice_language(language)
    sarvam.voiced(_opening(brand, offers, language) + script.may_follow(offers, language))


def answer(call_id: str) -> dict:
    """Pick up. The offers are saved, so key 1 means the same day even after midnight."""
    with store.session() as db:
        call, chat = _load(db, call_id)
        if chat.human or chat.status != "waiting":
            raise CallOver("This parcel no longer needs a call. Please check the chat.")
        ndr = db.get(store.Ndr, chat.ndr_id)
        if store.opted_out(db, chat.tenant_id, ndr.phone, ndr.awb):      # a STOP in another chat while it rang
            _end(db, call, chat, "cancelled")
            db.commit()
            raise CallOver("This number does not want to be called.")
        brand = ndr.brand
        if "offers" not in call.offer:
            # A new dict, because SQLAlchemy does not notice changes inside a JSON value.
            call.offer = {**call.offer, "offers": next_slots(2),
                          "language": script.voice_language(chat.language), "misses": 0}
        call.status = "answered"
        offers, language = call.offer["offers"], call.offer["language"]
    return {"lines": _opening(brand, offers, language), "keys": script.keys(offers, language),
            "may_follow": script.may_follow(offers, language)}


def press(call_id: str, digit: str) -> dict:
    """digit is "" for silence. A wrong key or silence repeats the menu once, then says goodbye."""
    with _lock, store.session() as db:
        call, chat = _load(db, call_id)
        if call.status != "answered":
            raise CallOver("Answer the call first.")
        offers, language = call.offer["offers"], call.offer["language"]
        valid = [str(n) for n in range(1, len(offers) + 1)] + ["3", "9"]
        if digit not in valid:
            misses = call.offer["misses"] + 1
            call.offer = {**call.offer, "misses": misses}
            if misses > 1:
                _end(db, call, chat, "done")
                return {"lines": [script.say("goodbye", language)], "keys": [], "ended": True}
            return {"lines": [script.say("again", language)] + script.menu(offers, language),
                    "keys": script.keys(offers, language), "ended": False}
        call.pressed = digit
        _end(db, call, chat, "done")
        # Stop is always honoured. The other keys do nothing once the chat or a person has moved on.
        moved_on = digit != "9" and (chat.human or chat.status != "waiting")
        conversation_id, tenant_id, visitor = chat.id, chat.tenant_id, call.offer.get("who")
        if digit == "9" and visitor:
            db.add(store.OptOut(tenant_id=tenant_id, who=visitor))  # ring-me must not ring this number again

    result = "done"
    if not moved_on:
        try:
            result = turn.press(conversation_id, digit, offers)
        except Exception as error:
            log.warning("key press failed for %s: %s", conversation_id, type(error).__name__)
            result = "unknown"
    offer = offers[int(digit) - 1] if digit in ("1", "2") else None
    return {"lines": [script.closing(result, language, offer)], "keys": [], "ended": True}


def hang_up(call_id: str, status: str | None = None) -> None:
    """Ringing and never picked up counts as missed. Hanging up an ended call does nothing."""
    with _lock, store.session() as db:
        call = db.get(store.Call, call_id)
        if not call or call.status not in ("ringing", "answered"):
            return
        chat = db.get(store.Conversation, call.conversation_id)
        _end(db, call, chat, status or ("done" if call.status == "answered" else "missed"))


def waiting_call_ids(db, conversation_id: str) -> list[str]:
    query = select(store.Call.id).where(store.Call.conversation_id == conversation_id,
                                        store.Call.status == "ringing")
    return list(db.scalars(query))
