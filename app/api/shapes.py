"""How our records look on the web pages. Shared by the desk and by the "Try it" page."""
import re

# An Indian mobile number standing on its own, so AWBs and ids are left alone.
PHONE = re.compile(r"(?<![A-Za-z0-9])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![A-Za-z0-9])")

TITLES = {
    "NDR_RECEIVED": "Delivery failed, parcel received from the courier",
    "CONVERSATION_STARTED": "We messaged the customer", "REMINDER_SENT": "Reminder sent",
    "CALL_STARTED": "Calling the customer", "CALL_ENDED": "Call ended",
    "WRITE_PLANNED": "Change saved, about to send it to the TMS",
    "WRITE_UNCLEAR": "TMS did not answer, checking the parcel before trying again",
    "WRITE_CHECKED": "Checked the parcel in the TMS", "WRITE_CONFIRMED": "TMS confirmed the change",
    "WRITE_REJECTED": "TMS refused the change", "PINCODE_REJECTED": "Pincode could not be used",
    "SENT_TO_DESK": "Sent to the desk", "TAKEN_OVER": "A person took over", "HANDED_BACK": "Handed back to the agent",
    "OPTED_OUT": "Customer asked us to stop", "REFUSED_AT_STOP": "Refused the parcel while stopping: no return was booked", "RESOLVED": "Resolved", "CLOSED": "Closed",
    "NOBODY_CAME": "Customer says nobody came to deliver", "UPSET": "Customer is upset about the service", "CANCEL_BOOKING": "Customer wants to cancel the booked delivery", "MISSING_PARCEL": "Marked as delivered, but the customer does not have it",
    "EXTRA_MONEY": "Customer says the rider asked for extra money", "RUDE_RIDER": "Customer says the rider was rude",
    "COMPLAINT": "Customer wants a complaint noted", "TOLD_TO_COLLECT": "Customer says the rider told them to fetch the parcel", "DELIVERY_FAILED": "Courier marked the delivery as failed",
    "REATTEMPT_SCHEDULED": "Courier booked a new delivery attempt", "ADDRESS_UPDATED": "Courier updated the address",
    "PAYMENT_LINK_SENT": "Courier sent a payment link", "RTO_CONFIRMED": "Parcel is going back to the seller",
    "BOOKING_COMPARED": "Compared our booking with the TMS",
    "CUSTOMER_OPTED_OUT": "Courier recorded that the customer opted out",
}

# Why the courier's system refused a change, in words the desk can act on.
REFUSALS = {
    "BAD_DATE": "That date cannot be booked.", "SUNDAY": "There are no deliveries on Sunday.",
    "BAD_SLOT": "That time slot does not exist.", "BAD_PINCODE": "That pincode is not valid.",
    "NOT_SERVICEABLE": "The courier does not deliver to that pincode.", "BAD_MODE": "That payment change is not allowed.",
    "BAD_ADDRESS": "The address is too short or incomplete.", "NOT_FOUND": "The courier has no parcel with this number.",
    "UNAUTHORIZED": "The courier did not accept our key.", "OPTED_OUT": "This customer asked us to stop.",
}


COMPARED = {"same": "It is there once, as agreed.", "moved": "Somebody changed the booking in the TMS.",
            "double": "The TMS shows more bookings than we made."}


def clean(value):
    """Hide any phone number inside text, including ones a customer typed."""
    if isinstance(value, str):
        return PHONE.sub(lambda m: "******" + m.group()[-4:], value)
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def iso(at):
    return at.isoformat() if at else None


CHANGES = {"reattempt": "Delivery", "address": "Address", "prepaid": "Pay online instead of cash", "rto": "Return",
           "opt_out": "No more messages"}
LANGUAGE_NAMES = {"en": "English", "hinglish": "Hinglish", "hi": "Hindi", "ta": "Tamil"}
SOURCES = {"webhook": "The courier's system told us", "poll": "Found when we checked the courier's list",
           "try": "Made on the test page", "eval": "Made by a tester"}


REASONS = {"CUSTOMER_NOT_REACHABLE": "Could not reach the customer", "ADDRESS_ISSUE": "Problem with the address",
           "FUTURE_DELIVERY_REQUESTED": "Asked for a later day", "CUSTOMER_REFUSED": "Refused the parcel",
           "COD_NOT_READY": "Cash was not ready"}

CALL_ENDS = {"done": "Answered", "missed": "Not answered", "cancelled": "Not needed any more",
             "failed": "The call did not go through"}


def entry(at: str, kind: str, detail, source: str) -> dict:
    title = TITLES.get(kind, kind.replace("_", " ").capitalize())
    return {"at": at, "kind": kind, "title": title, "detail": _in_words(kind, detail), "source": source}


def our_entries(events) -> list[dict]:
    """Our own steps. While the TMS is down we ask again and again; the page shows that once for each change."""
    rows, shown = [], set()
    for event in events:
        row = entry(iso(event.at), event.kind, event.detail, "ours")
        if event.kind == "WRITE_PLANNED":
            shown.clear()
        if event.kind in ("WRITE_UNCLEAR", "WRITE_CHECKED"):
            if (row["title"], row["detail"]) in shown:
                continue
            shown.add((row["title"], row["detail"]))
        rows.append(row)
    return rows


def _in_words(kind: str, detail) -> str:
    """One short line under the title. An event without its own wording is shown as "name: value"."""
    if not isinstance(detail, dict):
        return REASONS.get(detail) or _plain(detail)
    if kind.startswith("WRITE_"):
        return _write_in_words(kind, detail)
    if kind == "RESOLVED":
        return {"booked": "New delivery booked", "returned": "Going back to the seller"}.get(detail.get("outcome"), "")
    if kind == "BOOKING_COMPARED":
        return COMPARED.get(detail.get("result"), "")
    if kind == "NDR_RECEIVED":
        return SOURCES.get(detail.get("source"), "")
    if kind == "CONVERSATION_STARTED":
        return f"In {LANGUAGE_NAMES.get(detail.get('language'), 'English')}"
    if kind in ("SENT_TO_DESK", "TAKEN_OVER", "HANDED_BACK"):
        return _plain(detail.get("reason") or detail.get("by"))
    if kind == "CALL_STARTED":
        return {"browser": "In the browser", "twilio": "On the phone"}.get(detail.get("carrier"), "")
    if kind == "CALL_ENDED":
        how = CALL_ENDS.get(detail.get("status"), "")
        return f"{how}. Pressed {detail['pressed']}" if detail.get("pressed") else how
    if kind == "PINCODE_REJECTED":
        why = "the courier does not deliver there" if detail.get("why") == "not serviceable" else "there is no such pincode"
        return f"{detail.get('pincode')}: {why}"
    return _plain(detail)


def _write_in_words(kind: str, detail: dict) -> str:
    what = CHANGES.get(detail.get("kind"), "Change")
    values = [str(value) for key, value in (detail.get("payload") or {}).items() if value and key not in ("mode", "replace")]
    if values:
        what += ": " + ", ".join(values)
    if kind == "WRITE_CHECKED":
        return what + (". It is there, so it is not sent again" if detail.get("found") else ". It is not there")
    if kind == "WRITE_CONFIRMED":
        times = detail.get("attempts") or 0
        return what + (f". Sent {times} times with one key" if times > 1 else ". Sent once" if times else "")
    if kind == "WRITE_REJECTED":
        return f"{what}. {REFUSALS.get(detail.get('code'), 'No reason given.')}"
    return what


def _plain(detail) -> str:
    if isinstance(detail, dict):
        return ", ".join(f"{key}: {_plain(value)}" for key, value in detail.items() if value not in (None, "", {}, []))
    return "" if detail is None else str(detail)


def write_json(w) -> dict:
    error = w.error
    if w.status == "rejected":
        error = REFUSALS.get(w.error, "The courier's system refused this change.")
    return {"id": w.id, "kind": w.kind, "payload": w.payload, "status": w.status, "attempts": w.attempts, "by": w.by,
            "error": error, "created_at": iso(w.created_at), "settled_at": iso(w.settled_at)}
