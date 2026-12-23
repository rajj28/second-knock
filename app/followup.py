"""The ladder for a customer who does not reply: one reminder, one voice call, then the desk."""
import hashlib
import logging
import threading

from sqlalchemy import select

from app import clock, store
from app.agent import turn

log = logging.getLogger(__name__)

TICK_SECONDS = 20
ANSWERED_CALL_SECONDS = 300  # longer than any call, so a closed browser tab cannot hold the ladder for ever
QUIET_FROM, QUIET_UNTIL = 21, 8  # hours in India
NO_REPLY_AFTER_CALL = "No reply after a reminder and a call"
NO_REPLY_NO_CALL = "No reply after a reminder"  # eval chats and brands with calls off never ring

# The 20 second thread and the "skip the wait" button must not both take the same step.
_one_step_at_a_time = threading.Lock()


def quiet_now() -> bool:
    hour = clock.now().astimezone(clock.IST).hour
    return hour >= QUIET_FROM or hour < QUIET_UNTIL


def opted_out(db, tenant_id: str, phone: str, awb: str) -> bool:
    who = [awb, hashlib.sha256(phone.encode()).hexdigest()]
    query = select(store.OptOut.id).where(store.OptOut.tenant_id == tenant_id, store.OptOut.who.in_(who))
    return db.scalars(query).first() is not None


def _next_step(conversation_id: str, wait: bool) -> str:
    """Decides the step. With wait=True it is "nothing" until the brand's waiting time has passed."""
    with store.session() as db:
        chat = db.get(store.Conversation, conversation_id)
        if not chat or chat.human or chat.status != "waiting":
            return "nothing"
        ndr = db.get(store.Ndr, chat.ndr_id)
        if opted_out(db, chat.tenant_id, ndr.phone, ndr.awb):
            return "nothing"
        brand = db.get(store.Brand, ndr.brand)
        remind_after = brand.remind_after_min if brand else 45
        call_after = brand.call_after_min if brand else 45
        calls_enabled = brand.calls_enabled if brand else True

        query = select(store.Call).where(store.Call.conversation_id == chat.id, store.Call.status == "answered")
        if any((clock.now() - call.created_at).total_seconds() < ANSWERED_CALL_SECONDS for call in db.scalars(query)):
            return "nothing"  # someone is on the phone right now

        if not chat.reminded_at:
            step, minutes = "reminder", remind_after
        elif chat.channel != "eval" and calls_enabled and not chat.called_at:
            step, minutes = "call", call_after
        else:
            step, minutes = "desk", call_after
        times = [chat.created_at, chat.last_agent_at, chat.last_customer_at, chat.reminded_at, chat.called_at]
        quiet_minutes = (clock.now() - max(t for t in times if t)).total_seconds() / 60
    if wait and quiet_minutes < minutes:
        return "nothing"
    return step


def _ring(conversation_id: str) -> None:
    # The ladder only rings the browser phone. TMS numbers are never dialled: a real call needs consent (ring-me).
    with store.session() as db:
        chat = db.get(store.Conversation, conversation_id)
        chat.called_at = clock.now()
        db.add(store.Call(conversation_id=chat.id, carrier="browser", created_at=clock.now()))
        store.log_event(db, chat.tenant_id, chat.awb, "CALL_STARTED", chat.id, carrier="browser")


def _hand_to_desk(conversation_id: str) -> None:
    with store.session() as db:
        chat = db.get(store.Conversation, conversation_id)
        reason = NO_REPLY_AFTER_CALL if chat.called_at else NO_REPLY_NO_CALL
        query = select(store.Call).where(store.Call.conversation_id == chat.id,
                                         store.Call.status.in_(["ringing", "answered"]))
        for call in db.scalars(query):
            call.status, call.ended_at = "missed", clock.now()
            store.log_event(db, chat.tenant_id, chat.awb, "CALL_ENDED", chat.id, status="missed", pressed="")
    turn.to_desk(conversation_id, reason)


def _step(conversation_id: str, wait: bool) -> str:
    with _one_step_at_a_time:
        step = _next_step(conversation_id, wait)
        if step == "reminder":
            turn.remind(conversation_id)
            # Marked only after it was sent, so a failure is tried again.
            with store.session() as db:
                db.get(store.Conversation, conversation_id).reminded_at = clock.now()
        elif step == "call":
            _ring(conversation_id)
        elif step == "desk":
            _hand_to_desk(conversation_id)
        return step


def advance(conversation_id: str) -> str:
    """The "skip the wait" button. The visitor asked, so quiet hours and waiting times do not apply."""
    return _step(conversation_id, wait=False)


def tick() -> None:
    if quiet_now():
        return
    with store.session() as db:
        query = select(store.Conversation.id).where(
            store.Conversation.status == "waiting", store.Conversation.human.is_(False),
            store.Conversation.channel.in_(["web", "eval"]))
        waiting = list(db.scalars(query))
    for conversation_id in waiting:
        try:
            _step(conversation_id, wait=True)
        except Exception as error:  # one broken chat must not stop the others
            # Only the type: the message could carry a customer's details.
            log.warning("follow-up failed for %s: %s", conversation_id, type(error).__name__)


def _run_forever() -> None:
    while True:
        clock.sleep(TICK_SECONDS)
        try:
            tick()
        except Exception as error:
            log.warning("follow-up tick failed: %s", type(error).__name__)


def start_background() -> None:
    threading.Thread(target=_run_forever, name="followup", daemon=True).start()
