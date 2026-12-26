"""Call endpoints: the browser phone, Twilio's webhooks, and "ring my real phone"."""
import hashlib
import hmac
import re
import threading
from datetime import timedelta
from pathlib import PurePosixPath
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select

from app import clock, followup, store
from app.config import settings
from app.voice import flow, sarvam, script, twilio

router = APIRouter(prefix="/api/voice")
CALLS_PER_DAY = 10
ONE_PER_NUMBER = timedelta(hours=1)
OVER = {"lines": [], "ended": True}
_caps_lock = threading.Lock()  # two requests at once must not both slip under a limit


class Key(BaseModel):
    digit: str = ""


class RingMe(BaseModel):
    conversation_id: str
    phone: str
    consent: bool = False


@router.get("/status")
def status() -> dict:
    return {"real_calls": twilio.configured(), "test_phones_only": bool(settings.twilio_only_to)}


def _voiced(reply: dict) -> dict:
    lines = sarvam.voiced(reply["lines"])
    sarvam.voiced(reply.pop("may_follow", []))
    return {**reply, "lines": lines}


@router.get("/recordings/{name}.mp3")
def recording(name: str) -> FileResponse:
    file = sarvam.recording(name)
    if not file:
        raise HTTPException(404, "There is no recording of this line.")
    return FileResponse(file, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@router.post("/{call_id}/answer")
def answer(call_id: str) -> dict:
    try:
        return _voiced(flow.answer(call_id))
    except flow.CallOver as over:
        raise HTTPException(409, str(over))


@router.post("/{call_id}/press")
def press(call_id: str, key: Key) -> dict:
    try:
        return _voiced(flow.press(call_id, key.digit))
    except flow.CallOver as over:
        raise HTTPException(409, str(over))


@router.post("/{call_id}/hangup")
def hangup(call_id: str) -> dict:
    flow.hang_up(call_id)
    return {"ended": True}


def indian_mobile(phone: str) -> str | None:
    """+91XXXXXXXXXX, or None. Accepts spaces, dashes and a leading +91, 91 or 0."""
    digits = re.sub(r"[\s\-()]", "", phone)
    match = re.fullmatch(r"(?:\+91|91|0)?([6-9][0-9]{9})", digits)
    return "+91" + match.group(1) if match else None


def _reserve_call(conversation_id: str, phone: str) -> str:
    """Check the limits and save the call row in one go. Only a hash of the number is kept."""
    # Keyed with our secret: a plain hash of a phone number is easy to reverse.
    who = hmac.new(settings.session_secret.encode(), phone.encode(), hashlib.sha256).hexdigest()
    with _caps_lock, store.session() as db:
        chat = db.get(store.Conversation, conversation_id)
        if not chat:
            raise HTTPException(404, "We could not find this chat.")
        if chat.status != "waiting" or chat.human:
            raise HTTPException(409, "This parcel no longer needs a call.")
        ndr = db.get(store.Ndr, chat.ndr_id)
        in_chat = hashlib.sha256(phone.removeprefix("+91").encode()).hexdigest()      # how a STOP in any chat is kept: the TMS has ten digits
        stopped = db.scalars(select(store.OptOut.id).where(store.OptOut.who.in_((who, in_chat)))).first()
        if stopped or store.opted_out(db, chat.tenant_id, ndr.phone, ndr.awb):
            raise HTTPException(409, "Calls were stopped for this number or parcel.")
        query = select(store.Call).where(store.Call.carrier == "twilio",
                                         store.Call.created_at > clock.now() - timedelta(days=1))
        recent = list(db.scalars(query))
        ours = phone in settings.twilio_only_to.split()
        if not ours and any(c.offer.get("who") == who and clock.now() - c.created_at < ONE_PER_NUMBER for c in recent):
            raise HTTPException(429, "We already called this number. Please try again in an hour.")
        if len(recent) >= CALLS_PER_DAY:
            raise HTTPException(429, "The real calls for today are used up. Use the call in your browser.")
        brand = db.get(store.Brand, ndr.brand)
        if brand and not brand.calls_enabled:
            raise HTTPException(409, "This brand does not make calls.")
        browser_calls = flow.waiting_call_ids(db, chat.id)
        call = store.Call(conversation_id=chat.id, carrier="twilio", offer={"who": who}, created_at=clock.now())
        db.add(call)
        chat.called_at = chat.called_at or clock.now()
        store.log_event(db, chat.tenant_id, chat.awb, "CALL_STARTED", chat.id, carrier="twilio")
        brand_name, language = ndr.brand, chat.language
    for call_id in browser_calls:  # one phone rings at a time
        flow.hang_up(call_id)
    flow.record_ahead(brand_name, language)
    return call.id


@router.post("/ring-me")
def ring_me(body: RingMe) -> dict:
    if not twilio.configured():
        raise HTTPException(409, "Real phone calls are switched off here. Use the call in your browser.")
    if not body.consent:
        raise HTTPException(400, "Please tick the box to agree to one automated call.")
    phone = indian_mobile(body.phone)
    if not phone:
        raise HTTPException(400, "Please enter a 10 digit Indian mobile number.")
    if settings.twilio_only_to and phone not in settings.twilio_only_to.split():
        raise HTTPException(409, "Our phone line is a trial, so it rings only our own test phone. Use the call in your browser.")
    call_id = _reserve_call(body.conversation_id, phone)
    try:
        provider_id = twilio.place_call(call_id, phone)
    except twilio.CallFailed:
        flow.hang_up(call_id, "failed")
        raise HTTPException(502, "The phone service did not take the call. Use the call in your browser.")
    with store.session() as db:
        db.get(store.Call, call_id).provider_id = provider_id
    return {"call_id": call_id}


async def signed_form(request: Request) -> dict:
    """The posted fields, only if Twilio signed them."""
    pairs = parse_qsl((await request.body()).decode(), keep_blank_values=True)
    # Twilio signed the public address, which is not what we see behind a proxy.
    url = settings.public_url.rstrip("/") + request.url.path
    if request.url.query:
        url += "?" + request.url.query
    if not twilio.is_from_twilio(url, pairs, request.headers.get("X-Twilio-Signature", "")):
        raise HTTPException(403, "This request is not signed by Twilio.")
    return dict(pairs)


def _xml(call_id: str, reply: dict) -> Response:
    """The lines in our recorded voice. One that is not ready is read by Twilio: it does not wait for an answer for long."""
    lines = sarvam.voiced(reply["lines"])
    sarvam.voiced(reply.get("may_follow", []))
    ready = [line if sarvam.recording(PurePosixPath(line.get("audio") or "").stem, wait=1) else {**line, "audio": ""} for line in lines]
    return Response(twilio.twiml(call_id, ready, reply.get("ended", False)), media_type="application/xml")


@router.post("/twilio/{call_id}/menu")
def twilio_menu(call_id: str, form: dict = Depends(signed_form)) -> Response:
    try:
        return _xml(call_id, flow.answer(call_id))
    except flow.CallOver:
        return _xml(call_id, OVER)


@router.post("/twilio/{call_id}/key")
def twilio_key(call_id: str, form: dict = Depends(signed_form)) -> Response:
    try:
        return _xml(call_id, flow.press(call_id, form.get("Digits", "")))
    except flow.CallOver:
        return _xml(call_id, OVER)


@router.post("/twilio/{call_id}/status")
def twilio_status(call_id: str, form: dict = Depends(signed_form)) -> Response:
    ended = {"completed": None, "busy": "missed", "no-answer": "missed", "canceled": "missed", "failed": "failed"}
    if form.get("CallStatus") in ended:
        flow.hang_up(call_id, ended[form["CallStatus"]])
    return Response(status_code=204)
