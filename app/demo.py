"""The open demo desk belongs to everybody who has the link. What one visitor changes for all brands goes back after an hour."""
from datetime import timedelta

from sqlalchemy import select

from app import clock, pilot, store
from app.config import settings
from app.store import Brand, Event, log_event

MINUTES = 60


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


def _an_hour_ago(db, change: str, undone: str) -> bool:
    """True if the last of the two was the change, and nobody has touched it for an hour."""
    last = db.scalars(select(Event).where(Event.kind.in_([change, undone])).order_by(Event.id.desc()).limit(1)).first()
    return bool(last) and last.kind == change and last.at <= clock.now() - timedelta(minutes=MINUTES)
