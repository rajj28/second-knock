"""An in-memory copy of the courier's TMS, behaving as measured on the real sandbox, with faults on demand.

    fake = FakeTms()
    row = fake.add_ndr(pincode="560038")
    client = TmsClient("any-key", transport=fake.transport())
    fake.fail("lost_answer", on="POST")     # the next write is applied, then its answer is lost
    fake.chaos(seed=7, rate=0.3)            # or: every request may fail, repeatably
"""
import json
import random
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone

import httpx

from app import clock

FAULTS = ("lost_answer", "lost_answer_forget_key", "reset", "error_after_write",
          "server_error", "rate_limited", "connect_error")
NOT_SERVICEABLE = {"744101", "400001", "999999"}
SLOTS = ("morning", "afternoon", "evening")


class Refused(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


class FakeTms:
    """One TMS account. Every API key sees the same parcels; each key has its own rate limit."""

    def __init__(self, rate_limit=30):
        self.rate_limit = rate_limit
        self.ndrs = {}          # ndr_id -> NDR row
        self.shipments = {}     # awb -> shipment, with its timeline
        self.keys = {}          # Idempotency-Key -> saved answer, shared by the whole account
        self.webhooks = []
        self.wrong_keys = {"wrong-key"}
        self.requests = []      # (method, path) of every request that reached the TMS
        self._used = {}         # (api key, clock minute) -> requests
        self.faults = []        # (fault, only on requests whose "METHOD path" contains this)
        self._random = None

    # ---- what tests use ----

    def add_ndr(self, **fields) -> dict:
        """Create a failed delivery. Any row field can be given; name, line1 and pincode are shortcuts."""
        n = len(self.ndrs) + 1
        pincode = fields.pop("pincode", "400013")
        row = {"ndr_id": f"NDRFAKE{n:05d}", "awb": f"DLVFAKE{100000 + n}", "brand": "Plum",
               "reason_code": "CUSTOMER_NOT_REACHABLE", "courier_remark": "Phone switched off", "attempt_no": 1,
               "attempted_at": self._stamp(clock.now() - timedelta(hours=1)), "payment_mode": "COD",
               "cod_amount": 499,
               "customer": {"name": fields.pop("name", "Asha Rao"), "phone": "9000000000", "preferred_language": None},
               "address": {"line1": fields.pop("line1", "12 Lake Road"), "city": "Mumbai", "pincode": pincode},
               "items": [{"sku": "SKU1", "name": "Kurta", "qty": 1}], "status": "open", **fields}
        self.ndrs[row["ndr_id"]] = row
        self.shipments[row["awb"]] = {
            "awb": row["awb"], "brand": row["brand"], "status": "NDR", "payment_mode": row["payment_mode"],
            "cod_amount": row["cod_amount"], "address": {"landmark": "", **row["address"]}, "next_attempt": None,
            "opted_out": False, "payment_link": None,
            "timeline": [{"at": row["attempted_at"], "event": "DELIVERY_FAILED", "detail": row["courier_remark"]}]}
        return deepcopy(row)

    def events(self, awb: str) -> list[str]:
        return [e["event"] for e in self.shipments[awb]["timeline"]]

    def bookings(self, awb: str) -> list[dict]:
        return [e["detail"] for e in self.shipments[awb]["timeline"] if e["event"] == "REATTEMPT_SCHEDULED"]

    def fail(self, *faults: str, on: str = "") -> None:
        """Queue faults. Each hits the next request whose "METHOD path" contains `on`."""
        assert set(faults) <= set(FAULTS), faults
        self.faults += [(fault, on) for fault in faults]

    def chaos(self, seed: int, rate: float, faults=FAULTS) -> None:
        """Random faults on every request from now on. rate=0 turns them off."""
        self._random = (random.Random(seed), rate, faults) if rate else None

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    # ---- the wire ----

    def _handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        fault = self._next_fault(f"{request.method} {path}")
        if fault == "connect_error":
            raise httpx.ConnectError("reset during handshake", request=request)
        self.requests.append((request.method, path))
        api_key = request.headers.get("Authorization", "").removeprefix("Bearer ")
        if not api_key or api_key in self.wrong_keys:
            return self._error(401, "UNAUTHORIZED")
        now = clock.now()
        minute = (api_key, int(now.timestamp() // 60))
        self._used[minute] = self._used.get(minute, 0) + 1
        if fault == "rate_limited":
            return self._error(429, "RATE_LIMITED", {"Retry-After": "3"})
        if self.rate_limit and self._used[minute] > self.rate_limit:
            return self._error(429, "RATE_LIMITED", {"Retry-After": str(60 - int(now.timestamp() % 60))})
        if fault == "server_error":
            return self._error(500, "INTERNAL")
        response = self._answer(request)
        if fault in ("lost_answer", "lost_answer_forget_key"):
            if fault == "lost_answer_forget_key":
                self.keys.pop(request.headers.get("Idempotency-Key"), None)
            raise httpx.ReadTimeout("no answer", request=request)
        if fault == "reset":
            raise httpx.RemoteProtocolError("connection dropped", request=request)
        if fault == "error_after_write":
            return self._error(500, "INTERNAL")
        return response

    def _next_fault(self, line: str) -> str:
        for i, (fault, on) in enumerate(self.faults):
            if on in line:
                del self.faults[i]
                return fault
        if self._random:
            dice, rate, faults = self._random
            if dice.random() < rate:
                return dice.choice(faults)
        return ""

    def _error(self, status, code, headers=None):
        return httpx.Response(status, json={"error": {"code": code, "message": code}}, headers=headers)

    def _answer(self, request):
        parts = request.url.path.strip("/").split("/")[1:]     # drop "v1"
        body = json.loads(request.content or b"{}")
        try:
            if request.method == "GET" and parts == ["ndr"]:
                return httpx.Response(200, json=self._list(request.url.params))
            if request.method == "GET" and parts[0] == "shipments":
                return httpx.Response(200, json=deepcopy(self._shipment(parts[1])))
            if request.method == "GET" and parts[0] == "pincodes":
                valid = len(parts[1]) == 6 and parts[1].isdigit()
                serviceable = valid and parts[1] not in NOT_SERVICEABLE
                return httpx.Response(200, json={"pincode": parts[1], "valid": valid, "serviceable": serviceable})
            if request.method == "POST" and parts == ["sandbox", "ndr"]:
                row = self.add_ndr(reason_code=body["reason_code"], name=body["customer_name"],
                                   awb=f"DLVSFAKE{len(self.ndrs):05d}")
                self.ndrs[row["ndr_id"]]["customer"]["preferred_language"] = body["language"]
                return httpx.Response(201, json=deepcopy(self.ndrs[row["ndr_id"]]))
            if request.method == "POST" and parts == ["webhooks"]:
                self.webhooks.append(body["url"])
                return httpx.Response(201, json={"url": body["url"]})
            if request.method == "POST" and parts[0] == "shipments":
                return self._write(request.headers.get("Idempotency-Key"), parts[1], parts[2], body)
            raise Refused(404, "NOT_FOUND")
        except Refused as no:
            return self._error(no.status, no.code)

    def _list(self, params):
        if "awb" in params:
            rows = [r for r in self.ndrs.values() if r["awb"] == params["awb"]]
        else:
            rows = [r for r in self.ndrs.values() if r["status"] == params.get("status", "open")]
        rows.sort(key=lambda r: r["ndr_id"])
        page, per_page = int(params.get("page", 1)), min(int(params.get("per_page", 50)), 50)
        more = page * per_page < len(rows)
        return {"data": deepcopy(rows[(page - 1) * per_page: page * per_page]), "page": page,
                "per_page": per_page, "total": len(rows), "next_page": page + 1 if more else None}

    def _shipment(self, awb):
        if awb not in self.shipments:
            raise Refused(404, "NOT_FOUND")
        return self.shipments[awb]

    def _write(self, key, awb, action, body):
        if key in self.keys:    # even for another parcel or another body: the old answer, nothing written
            return httpx.Response(200, json=deepcopy(self.keys[key]), headers={"Idempotent-Replay": "true"})
        shipment = self._shipment(awb)
        if shipment["opted_out"]:
            raise Refused(409, "OPTED_OUT")
        if action == "reattempt":
            self._check_slot(body)
            shipment.update(status="REATTEMPT_SCHEDULED", next_attempt={"date": body["date"], "slot": body["slot"]})
            self._record(shipment, "REATTEMPT_SCHEDULED", dict(shipment["next_attempt"]), closes=True)
        elif action == "address":
            self._check_address(body)
            shipment["address"] = {k: body.get(k, "") for k in ("line1", "landmark", "city", "pincode")}
            self._record(shipment, "ADDRESS_UPDATED", dict(shipment["address"]))
        elif action == "payment-mode":
            if body.get("mode") != "prepaid":
                raise Refused(422, "BAD_MODE")
            shipment.update(payment_mode="PREPAID_PENDING", payment_link=f"https://pay.example/{awb}")
            self._record(shipment, "PAYMENT_LINK_SENT", shipment["payment_link"])
        elif action == "rto":
            shipment["status"] = "RTO_CONFIRMED"
            self._record(shipment, "RTO_CONFIRMED", body.get("reason", ""), closes=True)
        elif action == "opt-out":
            shipment["opted_out"] = True
            self._record(shipment, "CUSTOMER_OPTED_OUT", "")
        else:
            raise Refused(404, "NOT_FOUND")
        answer = {k: v for k, v in deepcopy(shipment).items() if k != "timeline"}
        if key:
            self.keys[key] = answer
        return httpx.Response(200, json=deepcopy(answer))

    def _check_slot(self, body):
        try:
            day = date.fromisoformat(body.get("date", ""))
        except ValueError:
            raise Refused(422, "BAD_DATE")
        if not clock.today() <= day <= clock.today() + timedelta(days=3):
            raise Refused(422, "BAD_DATE")
        if day.weekday() == 6:
            raise Refused(422, "SUNDAY")
        if body.get("slot") not in SLOTS:
            raise Refused(422, "BAD_SLOT")

    def _check_address(self, body):
        pincode = str(body.get("pincode", ""))
        if len(str(body.get("line1", "")).strip()) < 5:
            raise Refused(422, "BAD_ADDRESS")
        if len(pincode) != 6 or not pincode.isdigit():
            raise Refused(422, "BAD_PINCODE")
        if pincode in NOT_SERVICEABLE:
            raise Refused(422, "NOT_SERVICEABLE")

    def _record(self, shipment, event, detail, closes=False):
        shipment["timeline"].append({"at": self._stamp(clock.now()), "event": event, "detail": detail})
        if closes:
            for row in self.ndrs.values():
                if row["awb"] == shipment["awb"]:
                    row["status"] = "closed"

    def _stamp(self, moment: datetime) -> str:
        return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
