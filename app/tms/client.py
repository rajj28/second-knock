"""Talking to the courier's TMS: kept-open connections, a rate limit, retries for reads, and honest errors.

Every failure is one of three things, because a write is handled differently after each:
rejected (the TMS said no), not sent (certainly nothing happened) or unclear (it may have happened).
"""
import logging
import random
import threading
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

import httpx

from app import clock, store
from app.config import settings
from app.tms.faults import FaultTransport

log = logging.getLogger(__name__)

# The TMS allows 30 a minute. We stop at 28. Background work may use 12 of them, the rest is for people who are waiting.
LIMIT, BACKGROUND_LIMIT, WINDOW = 28, 12, 60.0

PATHS = {"reattempt": "reattempt", "address": "address", "prepaid": "payment-mode",
         "rto": "rto", "opt_out": "opt-out"}


class TmsRejected(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(f"{status} {code}")
        self.status, self.code = status, code


class TmsNotSent(Exception):
    """Certain that nothing happened."""


class TmsUnclear(Exception):
    """A write may or may not have happened."""


@dataclass(frozen=True)
class Pincode:
    pincode: str
    valid: bool
    serviceable: bool


class RateLimiter:
    """Counts the requests of the last 60 seconds for one API key."""

    def __init__(self):
        self._calls = deque()           # (time, was it a background call)
        self._paused_until = float("-inf")
        self._lock = threading.Lock()

    def acquire(self, background: bool, deadline: float) -> bool:
        """Wait for a free place. False if none will be free before the deadline."""
        while True:
            with self._lock:
                now = clock.monotonic()
                while self._calls and now - self._calls[0][0] >= WINDOW:
                    self._calls.popleft()
                wait = self._paused_until - now
                if wait <= 0:
                    wait = self._wait_for_place(background, now)
                if wait <= 0:
                    self._calls.append((now, background))
                    return True
            if now + wait > deadline:
                return False
            clock.sleep(wait + 0.01)     # a float leftover too small to sleep would loop for ever

    def _wait_for_place(self, background: bool, now: float) -> float:
        if len(self._calls) >= LIMIT:
            return self._calls[0][0] + WINDOW - now
        in_background = [at for at, is_background in self._calls if is_background]
        if background and len(in_background) >= BACKGROUND_LIMIT:
            return in_background[0] + WINDOW - now
        return 0

    def pause(self, seconds: float) -> None:
        with self._lock:
            self._paused_until = max(self._paused_until, clock.monotonic() + seconds)


_background: ContextVar[bool] = ContextVar("background", default=False)


@contextmanager
def in_background():
    """Requests made in here count as background work, which leaves the rest of the minute's requests to people."""
    before = _background.set(True)
    try:
        yield
    finally:
        _background.reset(before)


_limiters: dict[str, RateLimiter] = {}
_clients: dict[tuple, "TmsClient"] = {}
_pincodes: dict[str, Pincode] = {}
_seen: dict[str, dict] = {}         # API key -> awb -> (when, the parcel as last read or written)
_cache_lock = threading.Lock()
# Tests and the evaluation runner put fake.transport() here. None means the real network.
default_transport: httpx.BaseTransport | None = None


class TmsClient:
    def __init__(self, api_key: str, *, base_url: str = settings.tms_base_url, transport=None):
        self._http = httpx.Client(base_url=base_url, transport=transport,
                                  headers={"Authorization": f"Bearer {api_key}"})
        # Shared by every client of the same key, since the TMS counts per key.
        self.limiter = _limiters.setdefault(api_key, RateLimiter())
        self._seen = _seen.setdefault(api_key, {})

    def get_ndr(self, awb: str, budget: float = 15) -> dict | None:
        rows = self._retrying("GET", "/v1/ndr", budget, params={"awb": awb})["data"]
        if rows and rows[0].get("status") == "open" and awb not in self._seen:
            # While the TMS lists a failed delivery as open, nothing is booked and nothing is on its way back.
            # So this also answers "what does the parcel look like?", which saves one of our 30 calls a minute.
            parcel = {field: rows[0].get(field) for field in ("awb", "brand", "payment_mode", "cod_amount", "address")}
            self._seen[awb] = (clock.monotonic(), parcel | {"status": "NDR", "opted_out": False, "timeline": []})
        return rows[0] if rows else None

    def open_ndrs(self):
        """The open failures page by page, newest page first. Closing one moves later rows to earlier pages,
        so reading backwards can bring a row twice but cannot miss one."""
        def fetch(page):
            return self._retrying("GET", "/v1/ndr", 120, params={"status": "open", "page": page, "per_page": 50})
        first = fetch(1)
        last_page = max(1, -(-first["total"] // 50))
        for page in range(last_page, 0, -1):
            yield (first if last_page == 1 else fetch(page))["data"]

    def get_shipment(self, awb: str, budget: float = 15, max_age: float = 0) -> dict:
        """max_age: a copy read or written up to that many seconds ago is good enough."""
        at, shipment = self._seen.get(awb, (0, None))
        if shipment is None or clock.monotonic() - at >= max_age:
            shipment = self._retrying("GET", f"/v1/shipments/{awb}", budget)
            self._seen[awb] = (clock.monotonic(), shipment)
        return shipment

    def check_pincode(self, pincode: str, budget: float = 8) -> Pincode:
        if not pincode.isdigit():       # it goes into the URL, and it came from a customer
            return Pincode(pincode, False, False)
        if pincode not in _pincodes:
            reply = self._retrying("GET", f"/v1/pincodes/{pincode}", budget)
            _pincodes[pincode] = Pincode(pincode, reply["valid"], reply["serviceable"])
        return _pincodes[pincode]

    def post_once(self, awb: str, kind: str, payload: dict, key: str, timeout: float = 5) -> dict:
        """Exactly one attempt. Only the writer may decide whether to try again."""
        self._seen.pop(awb, None)       # until we hear back, we do not know what the parcel looks like
        reply = self._once("POST", f"/v1/shipments/{awb}/{PATHS[kind]}", clock.monotonic() + timeout,
                           timeout=timeout, json=payload, headers={"Idempotency-Key": key})
        if reply.get("awb") == awb:
            self._seen[awb] = (clock.monotonic(), reply)
        return reply

    def create_test_ndr(self, reason: str, language: str, name: str) -> dict:
        # A retry can at worst leave a spare test parcel in the sandbox.
        return self._retrying("POST", "/v1/sandbox/ndr", 8,
                              json={"reason_code": reason, "language": language, "customer_name": name})

    def register_webhook(self, url: str) -> dict:
        return self._retrying("POST", "/v1/webhooks", 15, json={"url": url})

    def _retrying(self, method, path, budget, **request) -> dict:
        """Try again with growing, jittered pauses until the time budget is used up."""
        deadline = clock.monotonic() + budget
        pause = 0.5
        while True:
            try:
                timeout = max(1.0, min(5.0, deadline - clock.monotonic()))
                return self._once(method, path, deadline, timeout, **request)
            except (TmsNotSent, TmsUnclear):
                wait = pause * random.uniform(0.5, 1.5)
                if clock.monotonic() + wait >= deadline:
                    raise
                clock.sleep(wait)
                pause = min(pause * 2, 8)

    def _once(self, method, path, deadline, timeout=5.0, **request) -> dict:
        if not self.limiter.acquire(_background.get(), deadline):
            raise TmsNotSent("rate limit")
        if method == "GET":             # part of the time may have gone into waiting for a place
            timeout = min(timeout, max(1.0, deadline - clock.monotonic()))
        try:
            response = self._http.request(method, path, timeout=httpx.Timeout(timeout, connect=min(3.0, timeout)),
                                          **request)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as error:
            raise TmsNotSent(type(error).__name__) from error
        except httpx.HTTPError as error:
            raise TmsUnclear(type(error).__name__) from error
        if response.status_code == 429:
            log.warning("the TMS says too many requests, pausing for %.0f seconds", _retry_after(response))
            self.limiter.pause(_retry_after(response))
            raise TmsNotSent("429")
        try:
            body = response.json()
        except ValueError:
            body = None
        if 400 <= response.status_code < 500:
            error = body.get("error") if isinstance(body, dict) else None
            code = error.get("code") if isinstance(error, dict) else None
            raise TmsRejected(response.status_code, code or f"HTTP_{response.status_code}")
        if not response.is_success or not isinstance(body, dict):
            raise TmsUnclear(f"HTTP {response.status_code}")
        return body


def _retry_after(response: httpx.Response) -> float:
    try:
        return float(response.headers.get("Retry-After", ""))
    except ValueError:
        return WINDOW


def client_for(tenant_id: str, faults: list[str] = ()) -> TmsClient:
    """One client per tenant, so connections stay open. "Try it" chats with faults get their own."""
    with _cache_lock:
        cached = _clients.get((tenant_id, tuple(faults)))
        if cached:
            return cached
        with store.session() as db:
            api_key = db.get(store.Tenant, tenant_id).api_key
        transport = default_transport
        if faults:
            transport = FaultTransport(transport or httpx.HTTPTransport(), faults)
        client = _clients[(tenant_id, tuple(faults))] = TmsClient(api_key, transport=transport)
        return client


def reset_caches() -> None:
    """For tests: forget clients, limits and pincodes."""
    _clients.clear()
    _limiters.clear()
    _pincodes.clear()
    _seen.clear()
