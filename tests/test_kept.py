"""One answer for all open desk pages: worked out once, and never old after something has been saved."""
import threading
import time
from datetime import timedelta

import pytest

from app import clock, store
from app.kept import kept
from app.metrics import COUNTED, load_parcels
from app.store import Brand, Event, Ndr, Tenant


@pytest.fixture
def asked(database):
    runs = []

    @kept(20)
    def brands(*_):
        runs.append(1)
        with store.session() as db:
            return sorted(brand.name for brand in db.query(Brand))
    brands.runs = runs
    return brands


def add(name):
    with store.session() as db:
        db.add(Brand(name=name))


def test_the_same_answer_until_something_is_saved(asked, fake_clock):
    assert asked() == asked() == [] and len(asked.runs) == 1
    add("Kiva")
    assert asked() == asked() == ["Kiva"] and len(asked.runs) == 2
    with store.session() as db:
        db.query(Brand).update({"name": "Nua"})
    assert asked() == ["Nua"]
    with store.session() as db:                 # reading is no reason to work it out again
        assert db.query(Brand).count() == 1
    asked()
    assert len(asked.runs) == 3


def test_time_passes_and_other_questions_have_their_own_answer(asked, fake_clock, monkeypatch):
    asked()
    asked(7)
    assert len(asked.runs) == 2
    later = clock.now() + timedelta(seconds=21)
    monkeypatch.setattr(clock, "now", lambda: later)
    asked()
    assert len(asked.runs) == 3


def test_something_saved_while_it_is_worked_out_is_not_missed(database):
    @kept(20)
    def brands():
        with store.session() as db:
            found = [brand.name for brand in db.query(Brand)]
        if not found:
            add("Kiva")
        return found
    assert brands() == [] and brands() == ["Kiva"]


def test_many_pages_at_once_cost_one_answer(database):
    runs = []

    @kept(20)
    def slow():
        runs.append(1)
        time.sleep(0.05)
        return len(runs)
    pages = [threading.Thread(target=slow) for _ in range(8)]
    for page in pages:
        page.start()
    for page in pages:
        page.join()
    assert runs == [1]


def test_an_error_is_not_kept(database):
    runs = []

    @kept(20)
    def fails_once():
        runs.append(1)
        if len(runs) == 1:
            raise ValueError
        return "fine"
    with pytest.raises(ValueError):
        fails_once()
    assert fails_once() == "fine"


def test_a_long_outage_does_not_make_the_lists_slow(database):
    with store.session() as db:
        db.add(Tenant(id="t1", api_key="k"))
        db.flush()
        db.add(Ndr(id="t1:1", tenant_id="t1", awb="DLV1", brand="Kiva", reason="customer_unavailable", attempted_at=clock.now()))
        db.add_all(Event(tenant_id="t1", awb="DLV1", kind=kind, detail={"kind": "reattempt", "try": n})
                   for n in range(200) for kind in ("WRITE_UNCLEAR", "WRITE_CHECKED"))
        db.add(Event(tenant_id="t1", awb="DLV1", kind="WRITE_UNCLEAR", detail={"kind": "address"}))
        db.add(Event(tenant_id="t1", awb="DLV1", kind="OPTED_OUT"))
    with store.session() as db:
        many, one = load_parcels(db)[0], load_parcels(db, ndr_id="t1:1")[0]
    assert [(e.kind, e.detail.get("kind")) for e in many.events] == [("WRITE_UNCLEAR", "reattempt"), ("WRITE_UNCLEAR", "address"), ("OPTED_OUT", None)]
    assert len(one.events) == 402 and many.opted_out and one.opted_out
    assert all(many.has_event(kind) == one.has_event(kind) for kind in COUNTED)
