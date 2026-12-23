"""Faults for the "Try it" page, so a visitor can break a write and watch it recover.

It sits between our client and the real TMS. Each named fault hits one write per parcel,
so chats can share a client and every new test parcel gets its own fault.
"""
import httpx

from app import clock

SLOW_SECONDS = 4


class FaultTransport(httpx.BaseTransport):
    def __init__(self, inner: httpx.BaseTransport, faults: list[str]):
        self.inner = inner
        self.faults = list(faults)          # "lost_answer", "server_error", "slow"
        self.fired = set()                  # (awb, fault)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        fault = self._take(request)
        if fault == "server_error":         # fails before reaching the TMS
            return httpx.Response(500, json={"error": {"code": "INTERNAL", "message": "Simulated"}}, request=request)
        if fault == "slow":
            clock.sleep(SLOW_SECONDS)
        response = self.inner.handle_request(request)
        if fault == "lost_answer":          # the TMS has done the work, we never hear about it
            response.read()
            response.close()
            raise httpx.ReadTimeout("Simulated lost answer", request=request)
        return response

    def _take(self, request: httpx.Request) -> str:
        parts = request.url.path.split("/")             # /v1/shipments/{awb}/{action}
        if request.method != "POST" or "shipments" not in parts:
            return ""
        for fault in self.faults:
            if (parts[-2], fault) not in self.fired:
                self.fired.add((parts[-2], fault))
                return fault
        return ""
