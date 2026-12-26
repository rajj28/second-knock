"""Plays every test chat through the same code as the live test hooks, against a TMS in memory, and scores the result.

    python -m evals.run              every set; saves evals/results.json, which the desk shows
    python -m evals.run --show 5     also prints the first five misses of each set

Each chat gets its own TMS account and starts at a fixed time, so a run gives the same result every day.
"""
import argparse
import json
import logging
import os
import shutil
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from multiprocessing import util
from pathlib import Path

from app import clock, followup, intake, metrics, store
from app.agent import turn
from app.config import settings
from app.tms import client as tms
from evals.judge import Outcome, unasked, verdict
from tests.fake_clock import MONDAY, FakeClock
from tests.fake_tms import FakeTms

HERE = Path(__file__).parent
KIND_OF_EVENT = {"REATTEMPT_SCHEDULED": "reattempt", "ADDRESS_UPDATED": "address", "PAYMENT_LINK_SENT": "prepaid",
                 "RTO_CONFIRMED": "rto", "CUSTOMER_OPTED_OUT": "opt_out"}
REMARKS = ["Pincode mismatch", "Address incomplete, house number missing", "Could not locate, landmark needed"]
OPEN = ("hindi_open", "tamil_english_open")
SEALED = ("hindi_sealed", "tamil_english_sealed")     # opened once, on 26 December, after the last change to the reader that was not about them
FRESH = ("mixed", "en", "hi", "ta", "second_round", "third_round", "fourth_round", "fifth_round", "sixth_round", "seventh_round", "eighth_round", "ninth_round", "tenth_round")
# What each round scored the one time it was unseen, before anything was fixed. Typed in from evals/HISTORY.md; no run can repeat it.
FIRST_SIGHT = (("Blind chats, open half", 140, 109), ("Mixed topics", 100, 83), ("Dialect, slang, typos", 180, 149), ("Second round", 120, 79), ("Third round", 80, 73),
               ("Fourth round", 120, 115), ("Fifth round", 120, 111), ("Sixth round", 140, 120), ("Seventh round", 200, 187), ("Eighth round", 240, 213),
               ("Ninth round", 240, 217), ("Tenth round", 200, 191), ("Blind chats, sealed half", 140, 114))
PLAYED_LIVE = (("First round, four players", 96, 72), ("Second round, after fixing what the first showed", 80, 68),
               ("Third round, after fixing what the second showed", 60, 55),
               ("Fourth round, after fixing what the third showed", 60, 53),
               ("Fifth round, after fixing what the fourth showed", 60, 55),
               ("Sixth round, with Gemma 4 reading too", 60, 56),
               ("Seventh round, after fixing what the sixth showed", 60, 56))
WORKERS = max(2, (os.cpu_count() or 4) // 2)
PICK_UP, BOOK_ON_CALL, CALL_MINUTES = 0.4, 0.5, 0.75     # assumptions for the cost of silent customers
_worlds = 0


def load(name: str) -> list[dict]:
    lines = (HERE / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
    chats = [json.loads(line) for line in lines]
    return [{"id": chat.get("id") or chat["conversation_id"], **chat} for chat in chats]


def sample_on(chat: dict, start: datetime) -> dict:
    """The samples give days as "in 1 or 2 days". Nobody delivers on a Sunday, so then Monday is the right answer."""
    gold = dict(chat["gold"])
    if gold["action"] == "reattempt":
        day = start.date() + timedelta(days=gold["day_offset"])
        gold["date"] = (day + timedelta(days=day.weekday() == 6)).isoformat()
    return {**chat, "gold": gold, "start": start}


def test_sets() -> list[dict]:
    samples = load("samples")
    week = [datetime(2026, 12, 22 + day, hour, 15, tzinfo=clock.IST) for day, hour in enumerate((9, 13, 16, 20, 11, 19))]
    sets = [
        {"name": "Sample conversations", "about": "The 300 chats that came with the brief, on a Monday morning.",
         "chats": [sample_on(chat, MONDAY) for chat in samples]},
        {"name": "Samples with a failing TMS", "about": "The same 300 chats while three in ten TMS requests fail: lost answers, resets, "
         "errors before and after the write, rate limits.", "chats": [sample_on(chat, MONDAY) for chat in samples], "faults": 0.3},
        {"name": "Samples on the other six days", "about": "The same 300 chats from Tuesday to Sunday at different hours. "
         "When \"tomorrow\" is a Sunday, Monday has to be offered.", "chats": [sample_on(chat, start) for start in week for chat in samples]},
        {"name": "Blind chats, open half", "about": "140 chats written by AI agents that never saw our code. We read the misses and "
         "improved the reader, so these are no longer unseen.", "chats": [chat for name in OPEN for chat in load(f"blind/{name}")]},
        {"name": "Later chats", "about": "1,740 more, written by AI agents in ten rounds to find edge cases in each language. At first sight 232 of "
         "the first 280 were right, 79 of the next 120 (113 after we corrected 35 labels, see evals/HISTORY.md), 73 of the next 80, 115 of the next 120, 111 of the next 120, 120 of the next 140, 187 of the next 200, 213 of the next 240, whose writers tried to catch us out, 217 of the next 240, and 191 of the last 200. "
         "We read the misses, so these are no longer unseen either.",
         "chats": [chat for name in FRESH for chat in load(f"fresh/{name}")]},
        {"name": "Blind chats, sealed half", "about": "140 more, kept closed until 26 December and then opened once, on finished code. At first sight "
         "the word rules alone got 114 right, and 119 with the AI reading too, as on this site. We then fixed what they showed, so they are no longer unseen.",
         "chats": [chat for name in SEALED for chat in load(f"blind/{name}")]},
    ]
    return sets


# --- One chat ----------------------------------------------------------------------------------------------------

def play(chat: dict, seed: int, faults: float) -> dict:
    """Plays one chat in a fresh TMS account and returns what came of it."""
    fake_clock, fake = _new_world(chat.get("start", MONDAY))
    fake.chaos(seed, faults)
    address = chat["reason_code"] == "ADDRESS_ISSUE"
    row = fake.add_ndr(reason_code=chat["reason_code"], courier_remark=REMARKS[seed % 3] if address else "Phone switched off",
                       cod_amount=799)
    tenant = f"t{_worlds}"
    with store.session() as db:
        db.add(store.Tenant(id=tenant, api_key=f"key-{tenant}"))
        db.flush()
        ndr_id = intake.save_ndr(db, tenant, row, "eval").id
    conversation_id, _ = turn.start(ndr_id, "eval")
    for message in chat["customer_turns"]:
        turn.receive(conversation_id, message)
    for _ in range(0 if chat["customer_turns"] else 3):            # a silent customer: let the waiting times pass
        followup.advance(conversation_id)
    _finish_writes(fake_clock)
    outcome, cost = _outcome(fake, row["awb"], conversation_id)
    return {"id": chat["id"], "language": chat["language"], "action": chat["gold"]["action"], "said": " / ".join(chat["customer_turns"]),
            "wanted": verdict(chat["gold"], outcome), "got": _in_words(outcome), "unasked": unasked(chat["gold"], outcome),
            "twice": len(fake.bookings(row["awb"])) > 1, "rescued": any(w["kind"] == "reattempt" for w in outcome.writes),
            "told": bool({"booked", "booked_formal"} & set(outcome.texts)), **cost}


def _new_world(start: datetime) -> tuple[FakeClock, FakeTms]:
    global _worlds
    if not _worlds:
        folder = tempfile.mkdtemp(prefix="second-knock-")
        store.open_db(os.path.join(folder, "evals.db"), scratch=True)
        util.Finalize(None, lambda: (store.close_db(), shutil.rmtree(folder, ignore_errors=True)), exitpriority=0)      # atexit does not run in worker processes
        logging.disable(logging.WARNING)
    _worlds += 1
    tms.reset_caches()
    fake_clock, fake = FakeClock(start), FakeTms()
    clock.now, clock.monotonic, clock.sleep = fake_clock.now, fake_clock.monotonic, fake_clock.sleep
    tms.default_transport = fake.transport()
    return fake_clock, fake


def _finish_writes(fake_clock: FakeClock) -> None:
    """The background job that settles unclear writes runs every ten seconds. Two minutes of it."""
    for _ in range(12):
        with store.session() as db:
            if not db.query(store.TmsWrite).filter(store.TmsWrite.status.in_(["planned", "sending", "unclear"])).count():
                return
        fake_clock.sleep(10)
        turn.tell_settled()


def _outcome(fake: FakeTms, awb: str, conversation_id: str) -> tuple[Outcome, dict]:
    writes = []
    for entry in fake.shipments[awb]["timeline"]:
        if entry["event"] in KIND_OF_EVENT:
            payload = fake.shipments[awb]["address"] if entry["event"] == "ADDRESS_UPDATED" else entry["detail"]
            writes.append({"kind": KIND_OF_EVENT[entry["event"]], "payload": payload})
    with store.session() as db:
        messages = [m for m in db.query(store.Message).filter_by(conversation_id=conversation_id) if m.sender == "agent"]
        events = [e.kind for e in db.query(store.Event).filter_by(conversation_id=conversation_id)]
        model = sum(call.cost_inr for call in db.query(store.ModelCall).filter_by(conversation_id=conversation_id))
    texts = [name for message in messages for name in (message.why or {}).get("text", [])]
    # Only messages that we start are paid for. Answers within 24 hours of the customer's message are free.
    return Outcome(writes, texts, events), {"model_inr": model, "message_inr": (1 + events.count("REMINDER_SENT")) * metrics.MESSAGE_INR}


def _in_words(outcome: Outcome) -> str:
    def words(write):
        details = " ".join(str(value) for value in write["payload"].values() if value) if write["kind"] in ("reattempt", "address") else ""
        return f"{write['kind']} {details}".strip()
    return ", ".join(words(write) for write in outcome.writes) or "no change"


# --- All chats ---------------------------------------------------------------------------------------------------

def summary(test_set: dict, results: list[dict]) -> dict:
    def split(key):
        groups = defaultdict(lambda: {"n": 0, "correct": 0})
        for result in results:
            groups[result[key]]["n"] += 1
            groups[result[key]]["correct"] += not result["wanted"]
        return dict(sorted(groups.items(), key=lambda item: -item[1]["n"]))
    misses = [{key: result[key] for key in ("id", "said", "wanted", "got")} for result in results if result["wanted"]]
    return {"name": test_set["name"], "about": test_set["about"], "total": len(results), "correct": len(results) - len(misses),
            "unasked": sum(result["unasked"] for result in results), "booked_twice": sum(result["twice"] for result in results),
            "by_language": split("language"), "by_action": split("action"), "misses": misses}


def cost(results: list[dict]) -> dict:
    """What the sample chats would cost on WhatsApp per rescued parcel. A rescue is a new slot confirmed in the TMS."""
    model, messages = (sum(result[key] for result in results) / len(results) for key in ("model_inr", "message_inr"))
    rescued = sum(result["rescued"] for result in results) / len(results)

    def real_life(replies: float) -> float:
        """Per 1 failed delivery: some customers reply, the others get a reminder and a call that some pick up."""
        answered_calls = (1 - replies) * PICK_UP
        spent = model * replies + metrics.MESSAGE_INR * (1 + 1 - replies) + answered_calls * CALL_MINUTES * metrics.CALL_MINUTE_INR
        return round(spent / (replies * rescued + answered_calls * BOOK_ON_CALL), 2)

    return {"model_inr_per_chat": round(model, 3), "message_inr_per_chat": round(messages, 3),
            "per_rescue_inr": round((model + messages) / rescued, 2),
            "scenarios": [{"replies": share, "per_rescue_inr": real_life(share)} for share in (0.2, 0.35, 0.6)],
            "note": f"A rescue is a new slot confirmed in the TMS: {rescued:.0%} of these chats. The scenarios add silent customers. They assume that "
                    f"{PICK_UP:.0%} of them pick up a {CALL_MINUTES * 60:.0f}-second call and {BOOK_ON_CALL:.0%} of those book: guesses, to be measured in week 1."}


def run() -> tuple[dict, dict]:
    sets, results = test_sets(), {}
    with ProcessPoolExecutor(WORKERS) as pool:
        waiting = {test_set["name"]: pool.map(play, test_set["chats"], range(len(test_set["chats"])),
                                              [test_set.get("faults", 0)] * len(test_set["chats"]), chunksize=10) for test_set in sets}
        for name, answers in waiting.items():
            results[name] = list(answers)
    report = {"run_at": datetime.now(clock.IST).isoformat(timespec="seconds"),
              "reader": " + ".join(settings.models) or "word rules, no AI",
              "sets": [summary(test_set, results[test_set["name"]]) for test_set in sets],
              "first_sight": [{"name": name, "total": total, "correct": correct} for name, total, correct in FIRST_SIGHT],
              "played_live": [{"name": name, "total": total, "correct": correct} for name, total, correct in PLAYED_LIVE], "cost": cost(results[sets[0]["name"]])}
    return report, results


def main() -> None:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--show", type=int, default=0)
    options = options.parse_args()
    report, _ = run()
    (HERE / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    for test_set in report["sets"]:
        languages = ", ".join(f"{name} {count['correct']}/{count['n']}" for name, count in test_set["by_language"].items())
        print(f"{test_set['name']}: {test_set['correct']} of {test_set['total']} ({languages}). "
              f"Changes nobody asked for: {test_set['unasked']}. Booked twice: {test_set['booked_twice']}.")
        for miss in test_set["misses"][:options.show]:
            print(f"  {miss['id']}: {miss['said']}\n    wanted {miss['wanted']}\n    got    {miss['got']}")
    print("Cost per rescue: ₹{per_rescue_inr}. {note}".format(**report["cost"]))
    print(", ".join(f"{case['replies']:.0%} reply: ₹{case['per_rescue_inr']}" for case in report["cost"]["scenarios"]))


if __name__ == "__main__":
    main()
