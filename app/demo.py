"""The open demo desk belongs to everybody who has the link, and nobody works on it.

What one visitor changes for all brands goes back after an hour. Cases that wait for a person are closed after three days.
"""
from datetime import timedelta

from sqlalchemy import or_, select

from app import clock, pilot, store
from app.config import settings
from app.store import Brand, Conversation, Event, Message, Ndr, log_event

MINUTES = 60
DAYS = 3


def resets_after() -> int | None:
    """Minutes until a change goes back, for the pages that say so. None on a real desk, where changes stay."""
    return MINUTES if settings.show_demo_passcode else None


def tidy() -> None:
    if not resets_after():
        return
    with store.session() as db:
        if _an_hour_ago(db, "BRAND_CHANGED", "BRANDS_RESET"):
            usual = store.default_brand()
            for brand in db.scalars(select(Brand)):
                for column in Brand.__table__.columns:
                    if column.name != "name":
                        setattr(brand, column.name, getattr(usual, column.name))
            log_event(db, "", "", "BRANDS_RESET", by="Demo")
        if _an_hour_ago(db, "PILOT_PAUSED", "PILOT_RESUMED"):
            pilot.set_paused(db, False, "Demo")
        _close_old_cases(db)


def _an_hour_ago(db, change: str, undone: str) -> bool:
    """True if the last of the two was the change, and nobody has touched it for an hour."""
    last = db.scalars(select(Event).where(Event.kind.in_([change, undone])).order_by(Event.id.desc()).limit(1)).first()
    return bool(last) and last.kind == change and last.at <= clock.now() - timedelta(minutes=MINUTES)


def _close_old_cases(db) -> None:
    """Without this the queue would only grow. Never a chat of the test hooks: those belong to whoever tests."""
    since = clock.now() - timedelta(days=DAYS)
    lately = select(Message.id).where(Message.conversation_id == Conversation.id, Message.at > since).exists()
    for chat in db.scalars(select(Conversation).where(
            Conversation.channel != "eval", or_(Conversation.status == "desk", Conversation.human), Conversation.created_at <= since, ~lately)):
        stopped = store.opted_out(db, chat.tenant_id, db.get(Ndr, chat.ndr_id).phone, chat.awb)
        booked = chat.state.get("booked") and not chat.state.get("returned")
        chat.status = "opted_out" if stopped else "resolved" if booked else "closed"
        chat.human, chat.taken_by, chat.desk_reason = False, None, None
        log_event(db, chat.tenant_id, chat.awb, "CLOSED", chat.id, reason=f"No news for {DAYS} days, and nobody works on this demo desk")
