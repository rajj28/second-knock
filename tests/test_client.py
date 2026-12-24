"""The TMS client against the fake TMS."""
import threading
from collections import deque
from datetime import timedelta

import httpx
import pytest

from app import clock, store
from app.tms import client as tms
from app.tms.faults import FaultTransport
from tests.fake_tms import FakeTms


@pytest.fixture
def fake(fake_clock):
    tms.reset_caches()
    yield FakeTms()
    tms.reset_caches()


def client_of(fake, key="key-a"):
    return tms.TmsClient(key, transport=fake.transport())


def test_a_lost_answer_waits_for_a_write_that_was_done():
    """On a bad line the first try may never arrive. The visitor still has to see the answer to the second one get lost."""
    answers = [httpx.ConnectError("down"), httpx.Response(500), httpx.Response(200), httpx.Response(200)]

    def tms_server(request):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    line = httpx.Client(transport=FaultTransport(httpx.MockTransport(tms_server), ["lost_answer"]), base_url="http://tms")
    with pytest.raises(httpx.ConnectError):
        line.post("/v1/shipments/A1/reattempt")
    assert line.post("/v1/shipments/A1/reattempt").status_code == 500
    with pytest.raises(httpx.ReadTimeout):
        line.post("/v1/shipments/A1/reattempt")
    assert line.post("/v1/shipments/A1/reattempt").status_code == 200


def test_reads_retry_through_every_fault(fake):
    awb = fake.add_ndr()["awb"]
    fake.fail("server_error", "connect_error", "reset", "rate_limited", "lost_answer")
    assert client_of(fake).get_shipment(awb, budget=60)["awb"] == awb


def test_read_gives_up_inside_its_budget(fake):
    awb = fake.add_ndr()["awb"]
    fake.chaos(seed=1, rate=1, faults=("server_error",))
    start = clock.monotonic()
    with pytest.raises(tms.TmsUnclear):
        client_of(fake).get_shipment(awb, budget=10)
    assert clock.monotonic() - start <= 10


def test_a_read_that_waited_for_its_place_still_ends_in_time(fake):
    awb = fake.add_ndr()["awb"]
    client = client_of(fake)
    given = []
    send = client._http.request
    client._http.request = lambda *args, timeout, **more: given.append(timeout.read) or send(*args, timeout=timeout, **more)
    client.limiter.pause(8)
    client.get_shipment(awb, budget=10)
    assert given[0] <= 2


@pytest.mark.parametrize("fault,error", [
    ("connect_error", tms.TmsNotSent), ("rate_limited", tms.TmsNotSent), ("lost_answer", tms.TmsUnclear),
    ("reset", tms.TmsUnclear), ("server_error", tms.TmsUnclear), ("error_after_write", tms.TmsUnclear)])
def test_post_once_tries_once_and_names_the_failure(fake, fault, error):
    awb = fake.add_ndr()["awb"]
    fake.fail(fault)
    with pytest.raises(error):
        client_of(fake).post_once(awb, "opt_out", {}, "key-1")
    assert len(fake.requests) == (0 if fault == "connect_error" else 1)


def test_refusals_carry_status_and_code(fake):
    awb = fake.add_ndr()["awb"]
    client = client_of(fake)
    with pytest.raises(tms.TmsRejected) as no:
        client.post_once(awb, "reattempt", {"date": "2026-12-27", "slot": "morning"}, "key-1")   # out of range
    assert (no.value.status, no.value.code) == (422, "BAD_DATE")
    client.post_once(awb, "opt_out", {}, "key-2")
    with pytest.raises(tms.TmsRejected) as no:
        client.post_once(awb, "rto", {"reason": "x"}, "key-3")
    assert (no.value.status, no.value.code) == (409, "OPTED_OUT")


def test_429_pauses_the_key(fake):
    awb = fake.add_ndr()["awb"]
    client = client_of(fake)
    fake.fail("rate_limited")
    with pytest.raises(tms.TmsNotSent):
        client.post_once(awb, "opt_out", {}, "key-1")
    start = clock.monotonic()
    client.get_shipment(awb)
    assert clock.monotonic() - start >= 3


def test_pagination_does_not_miss_rows_while_ndrs_close(fake):
    ids = [fake.add_ndr()["ndr_id"] for _ in range(130)]
    inner = fake.transport()

    def close_some_after_each_page(request):
        response = inner.handle_request(request)
        if request.url.params.get("page"):
            still_open = [i for i in ids if fake.ndrs[i]["status"] == "open"]
            for ndr_id in still_open[:3]:
                fake.ndrs[ndr_id]["status"] = "closed"
        return response

    client = tms.TmsClient("key-a", transport=httpx.MockTransport(close_some_after_each_page))
    seen = {row["ndr_id"] for page in client.open_ndrs() for row in page}       # some come twice, which does no harm
    assert {i for i in ids if fake.ndrs[i]["status"] == "open"} <= seen


def test_get_ndr_and_pincode_cache(fake):
    row = fake.add_ndr()
    client = client_of(fake)
    assert client.get_ndr(row["awb"])["ndr_id"] == row["ndr_id"]
    assert client.get_ndr("NOPE") is None
    fake.requests.clear()
    assert client.get_shipment(row["awb"], max_age=60)["status"] == "NDR" and not fake.requests     # an open failure says it all
    assert client.get_shipment(row["awb"])["timeline"]                                              # unless we want it fresh
    assert client.check_pincode("560038") == tms.Pincode("560038", True, True)
    assert not client.check_pincode("744101").serviceable
    assert not client.check_pincode("12/3").valid
    count = len(fake.requests)
    client.check_pincode("560038")
    assert len(fake.requests) == count


def test_sandbox_ndr_and_webhook(fake):
    client = client_of(fake)
    row = client.create_test_ndr("ADDRESS_ISSUE", "ta", "Devi")
    assert row["awb"].startswith("DLVS") and row["customer"]["preferred_language"] == "ta"
    client.register_webhook("https://example.test/hook")
    assert fake.webhooks == ["https://example.test/hook"]


def test_client_for_is_cached_and_faults_fire_once_per_parcel(fake, database, monkeypatch):
    with store.session() as db:
        db.add(store.Tenant(id="t1", api_key="key-a"))
    monkeypatch.setattr(tms, "default_transport", fake.transport())
    assert tms.client_for("t1") is tms.client_for("t1")
    client = tms.client_for("t1", ["server_error", "lost_answer"])
    assert client.limiter is tms.client_for("t1").limiter
    assert isinstance(client._http._transport, FaultTransport)
    for awb in (fake.add_ndr()["awb"], fake.add_ndr()["awb"]):
        for expected in ("HTTP 500", "ReadTimeout"):
            with pytest.raises(tms.TmsUnclear, match=expected):
                client.post_once(awb, "opt_out", {}, f"{awb}-1")
        assert fake.events(awb).count("CUSTOMER_OPTED_OUT") == 1     # only the lost answer got through
        assert client.post_once(awb, "opt_out", {}, f"{awb}-1")["opted_out"]


def test_slow_fault_still_succeeds(fake):
    awb = fake.add_ndr()["awb"]
    client = tms.TmsClient("key-a", transport=FaultTransport(fake.transport(), ["slow"]))
    start = clock.monotonic()
    assert client.post_once(awb, "opt_out", {}, "key-1")["opted_out"]
    assert clock.monotonic() - start == 4


def test_limiter_keeps_places_for_live_chats(fake):
    limiter = tms.RateLimiter()
    now = clock.monotonic()
    assert all(limiter.acquire(True, now) for _ in range(12))
    assert not limiter.acquire(True, now)
    assert all(limiter.acquire(False, now) for _ in range(16))
    assert not limiter.acquire(False, now)
    assert limiter.acquire(False, now + 60)


def test_limiter_with_eight_threads(fake_clock, monkeypatch):
    lock = threading.Lock()

    def sleep(seconds):     # the shared clock only moves forward, however many threads sleep at once
        target = clock.now() + timedelta(seconds=seconds)
        with lock:
            fake_clock.time = max(fake_clock.time, target)

    monkeypatch.setattr(clock, "sleep", sleep)
    granted = []

    class Recorded(deque):
        def append(self, call):
            granted.append(call)
            super().append(call)

    limiter = tms.RateLimiter()
    limiter._calls = Recorded()

    def worker(background):
        for _ in range(25):
            assert limiter.acquire(background, clock.monotonic() + 10_000)

    threads = [threading.Thread(target=worker, args=(i % 2 == 0,)) for i in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    assert len(granted) == 200
    for start, _ in granted:
        inside = [background for at, background in granted if start <= at < start + 60]
        assert len(inside) <= 28 <= 30 and sum(inside) <= 12
