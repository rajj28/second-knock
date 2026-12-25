"""Passcode sign-in for the desk. The cookie carries a name and an expiry, signed so it cannot be edited."""
import base64
import hashlib
import hmac
import json

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from app import clock
from app.config import settings
from app.limits import visitor

router = APIRouter(prefix="/api")
COOKIE, HOURS = "desk", 12
MAX_WRONG, WINDOW_SECONDS = 10, 600
_wrong: dict[str, list[float]] = {}  # address -> times of wrong passcodes; a restart clears it


class Login(BaseModel):
    passcode: str
    name: str


def _sign(body: str) -> str:
    # The default secret is in the source and an empty one is no secret, so on a public address anyone could forge a cookie with it.
    if settings.public_url and settings.session_secret in ("", "local-development-only"):
        raise RuntimeError("Set SESSION_SECRET before running on a public address.")
    return hmac.new(settings.session_secret.encode(), body.encode(), hashlib.sha256).hexdigest()


def require_desk(request: Request) -> str:
    body, _, signature = request.cookies.get(COOKIE, "").partition(".")
    if body and hmac.compare_digest(signature.encode(), _sign(body).encode()):
        data = json.loads(base64.urlsafe_b64decode(body))
        if data["until"] > clock.now().timestamp():
            return data["name"]
    raise HTTPException(401, "Please sign in.")


@router.get("/login")
def demo_passcode():
    return {"demo": settings.desk_passcode if settings.show_demo_passcode else None}


@router.post("/login")
def login(form: Login, request: Request, response: Response):
    address, now = visitor(request), clock.now().timestamp()
    recent = [at for at in _wrong.get(address, []) if now - at < WINDOW_SECONDS]
    if len(recent) >= MAX_WRONG:
        raise HTTPException(429, "Too many wrong passcodes. Try again in 10 minutes.")
    if not hmac.compare_digest(form.passcode.encode(), settings.desk_passcode.encode()):
        _wrong[address] = recent + [now]
        raise HTTPException(401, "That passcode is not right.")
    name = form.name.strip()[:40]
    if not name:
        raise HTTPException(400, "Please enter your name.")
    body = base64.urlsafe_b64encode(json.dumps({"name": name, "until": now + HOURS * 3600}).encode()).decode()
    response.set_cookie(COOKIE, f"{body}.{_sign(body)}", max_age=HOURS * 3600, httponly=True,
                        samesite="lax", secure=settings.public_url.startswith("https"))
    return {"name": name}


@router.get("/me")
def me(request: Request):
    return {"name": require_desk(request)}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE)
    return {"ok": True}
