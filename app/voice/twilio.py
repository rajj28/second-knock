"""The real phone: place a call with Twilio's REST API, answer its webhooks with TwiML, check they are from Twilio.

A free trial account is enough to try it (tested on 26 December 2026): Twilio plays its own notice first and rings
only verified numbers, so TWILIO_ONLY_TO lists them. Calling customers needs an upgraded account, and in India a
registered company, an approved number and consent.
"""
import base64
import hashlib
import hmac
from xml.sax.saxutils import escape, quoteattr

import httpx

from app.config import settings

API = "https://api.twilio.com/2010-04-01"
VOICES = {"en-IN": "Google.en-IN-Wavenet-A", "hi-IN": "Google.hi-IN-Wavenet-A", "ta-IN": "Google.ta-IN-Wavenet-C"}
KEY_WAIT_SECONDS = 8


class CallFailed(Exception):
    """Twilio did not take the call. Carries no phone number."""


def configured() -> bool:
    # PUBLIC_URL too: Twilio has to reach us to ask what to say.
    return all((settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_from, settings.public_url))


def webhook_url(call_id: str, step: str) -> str:
    return f"{settings.public_url.rstrip('/')}/api/voice/twilio/{call_id}/{step}"


def place_call(call_id: str, phone: str, *, transport=None) -> str:
    """Rings the phone and returns Twilio's call id."""
    data = {"To": phone, "From": settings.twilio_from, "Url": webhook_url(call_id, "menu"),
            "StatusCallback": webhook_url(call_id, "status"), "Timeout": "30"}
    try:
        with httpx.Client(timeout=10, transport=transport) as client:
            reply = client.post(f"{API}/Accounts/{settings.twilio_account_sid}/Calls.json", data=data,
                                auth=(settings.twilio_account_sid, settings.twilio_auth_token))
    except httpx.HTTPError as error:
        raise CallFailed(type(error).__name__) from None
    # Twilio's error text can repeat the number, so only the status code is kept.
    if reply.status_code >= 300:
        raise CallFailed(f"status {reply.status_code}")
    return reply.json()["sid"]


def _speak(lines: list[dict]) -> str:
    """Our own recording of the line, the same voice as in the browser. Without one Twilio reads the line itself."""
    return "".join(f"<Play>{escape(settings.public_url.rstrip('/') + line['audio'])}</Play>" if line.get("audio") else
                   f"<Say voice={quoteattr(VOICES[line['lang']])} language={quoteattr(line['lang'])}>{escape(line['text'])}</Say>"
                   for line in lines)


def twiml(call_id: str, lines: list[dict], ended: bool) -> str:
    if ended:
        body = _speak(lines) + "<Hangup/>"
    else:
        # actionOnEmptyResult: silence must reach us too, so the menu can be repeated once.
        body = (f'<Gather input="dtmf" numDigits="1" timeout="{KEY_WAIT_SECONDS}" method="POST" '
                f'actionOnEmptyResult="true" action={quoteattr(webhook_url(call_id, "key"))}>{_speak(lines)}</Gather>')
    return f'<?xml version="1.0" encoding="UTF-8"?><Response>{body}</Response>'


def signature(url: str, params: list[tuple[str, str]], token: str) -> str:
    """Twilio's rule (docs/usage/webhooks/webhooks-security): "Twilio sorts these parameters alphabetically and
    appends them to the URL", then "hashes the data with HMAC-SHA1, using your account auth token as the secret
    key". As in their own validator: name then value with nothing between, and the digest in base64."""
    text = url + "".join(name + value for name, value in sorted(set(params)))
    return base64.b64encode(hmac.new(token.encode(), text.encode(), hashlib.sha1).digest()).decode()


def is_from_twilio(url: str, params: list[tuple[str, str]], received: str) -> bool:
    if not settings.twilio_auth_token:
        return False
    expected = signature(url, params, settings.twilio_auth_token)
    return hmac.compare_digest(expected.encode(), received.encode())
