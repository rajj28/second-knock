"""Which days and slots the TMS accepts: today to three days ahead, never a Sunday."""
from datetime import date, timedelta

from app import clock
from app.agent.types import SLOTS

DAYS_AHEAD = 3
SUNDAY = 6
# A slot can be booked for today only before it starts (hours in India).
SLOT_STARTS = {"morning": 9, "afternoon": 12, "evening": 16}


def open_slots(day: date) -> list[str]:
    """Slots that can still be booked on this day. Empty if the day cannot be used at all."""
    today = clock.today()
    if day < today or day > today + timedelta(days=DAYS_AHEAD) or day.weekday() == SUNDAY:
        return []
    if day == today:
        hour = clock.now().astimezone(clock.IST).hour
        return [slot for slot in SLOTS if hour < SLOT_STARTS[slot]]
    return list(SLOTS)


def delivery_days() -> list[date]:
    days = [clock.today() + timedelta(days=n) for n in range(DAYS_AHEAD + 1)]
    return [day for day in days if open_slots(day)]


def next_slots(count: int = 2) -> list[dict]:
    """The next bookable slots from tomorrow on, for messages and calls that must offer something."""
    days = [day for day in delivery_days() if day > clock.today()]
    offers = [{"date": day.isoformat(), "slot": slot} for day in days for slot in ("morning", "evening")]
    return offers[:count]
