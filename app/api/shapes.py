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
    "OPTED_OUT": "Customer asked us to stop", "RESOLVED": "Resolved", "CLOSED": "Closed",
    "NOBODY_CAME": "Customer says nobody came to deliver", "DELIVERY_FAILED": "Courier marked the delivery as failed",
    "REATTEMPT_SCHEDULED": "Courier booked a new delivery attempt", "ADDRESS_UPDATED": "Courier updated the address",
    "PAYMENT_LINK_SENT": "Courier sent a payment link", "RTO_CONFIRMED": "Parcel is going back to the seller",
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


def entry(at: str, kind: str, detail, source: str) -> dict:
    title = TITLES.get(kind, kind.replace("_", " ").capitalize())
    return {"at": at, "kind": kind, "title": title, "detail": _plain(detail), "source": source}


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
