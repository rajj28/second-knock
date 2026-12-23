"""Keeps one visitor from using up the public pages. The contest test hooks have no limit of this kind."""
import threading

from fastapi import HTTPException, Request

from app import clock
from app.config import settings


def visitor(request: Request) -> str:
    """The visitor's address. Behind a proxy it is in a header that the proxy sets and a visitor cannot fake."""
    direct = request.client.host if request.client else ""
    return request.headers.get(settings.client_ip_header, direct) if settings.client_ip_header else direct


class Limit:
    """At most `count` requests in `seconds` from one address. In memory only, so a restart clears it."""

    def __init__(self, count: int, seconds: int):
        self.count, self.seconds = count, seconds
        self._seen: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def __call__(self, request: Request) -> None:
        who, now = visitor(request), clock.monotonic()
        with self._lock:
            if len(self._seen) > 5000:          # forget addresses that have gone quiet
                self._seen = {a: times for a, times in self._seen.items() if now - times[-1] < self.seconds}
            recent = [at for at in self._seen.get(who, []) if now - at < self.seconds]
            if len(recent) >= self.count:
                wait = int(recent[0] + self.seconds - now) + 1
                raise HTTPException(429, f"That was a lot at once. Please try again in {wait} seconds.", {"Retry-After": str(wait)})
            self._seen[who] = recent + [now]
