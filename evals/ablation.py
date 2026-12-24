"""What does each protection against double bookings buy? Take them away one at a time and count the damage.

    python -m evals.ablation         prints the table and saves evals/ablation.json, which the desk shows

The same 300 sample chats, against the same TMS in memory that fails three in ten requests: answers lost after the write,
errors after the write, resets, rate limits, and now and then an Idempotency-Key it has forgotten.
"""
import json
import uuid
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from app.tms import client as tms, writer
from evals import run
from tests.fake_clock import MONDAY

FAULTS = 0.3
HERE = Path(__file__).parent
_look_first, _post = writer._look_first, writer._post


def _no_look(client, write, budget):
    return False


def _new_key_each_time(client, write, timeout):
    write.key = uuid.uuid4().hex
    _post(client, write, timeout)


def _one_try(client, write, timeout):
    try:
        _post(client, write, timeout)
    except tms.TmsUnclear as error:
        writer._settle(write, "rejected", error=f"gave up: {error}")


def _hope(client, write, timeout):
    try:
        _post(client, write, timeout)
    except tms.TmsUnclear:
        writer._settle(write, "confirmed", reply={})


# name: (what replaces the look before sending, what replaces the sending)
VARIANTS = {
    "As built: same key, and we read the parcel before we send again": (_look_first, _post),
    "Without reading the parcel first: same key, sent again at once": (_no_look, _post),
    "Without the key: we only read the parcel first": (_look_first, _new_key_each_time),
    "Without both: sent again until there is an answer": (_no_look, _new_key_each_time),
    "No second try: a lost answer counts as a failure": (_no_look, _one_try),
    "A lost answer counts as a success": (_no_look, _hope),
}


def play(name: str, chat: dict, seed: int) -> dict:
    writer._look_first, writer._post = VARIANTS[name]
    try:
        return run.play(chat, seed, FAULTS)
    finally:
        writer._look_first, writer._post = _look_first, _post


def count(name: str, results: list[dict]) -> dict:
    return {"name": name, "chats": len(results),
            "right": sum(not r["wanted"] for r in results),
            "booked_twice": sum(r["twice"] for r in results),
            "false_promise": sum(r["told"] and not r["rescued"] for r in results),
            "left_in_doubt": sum(r["rescued"] and not r["told"] for r in results)}


def main() -> None:
    chats = [run.sample_on(chat, MONDAY) for chat in run.load("samples")]
    with ProcessPoolExecutor(run.WORKERS) as pool:
        waiting = {name: pool.map(play, [name] * len(chats), chats, range(len(chats)), chunksize=10) for name in VARIANTS}
        rows = [count(name, list(results)) for name, results in waiting.items()]
    (HERE / "ablation.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("right  booked twice  told booked, but not booked  booked, but not told")
    for row in rows:
        print(f"{row['right']:5}  {row['booked_twice']:12}  {row['false_promise']:27}  {row['left_in_doubt']:20}  {row['name']}")


if __name__ == "__main__":
    main()
