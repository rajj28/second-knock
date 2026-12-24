"""Plays ten customers over the two test hooks of a running server, then reads each parcel in the TMS.

    TMS_API_KEY=... python -m evals.live https://second-knock.fly.dev

It makes ten parcels in the sandbox account of that key. The sandbox allows 30 requests a minute per key, and this script and
the server share them, so one answer near the end can take up to 20 seconds. Ends with exit code 1 if a parcel is not as the
customer wanted it."""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import httpx

TMS = os.environ.get("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net")


def booked(day: date, slot: str):
    return lambda parcel: (parcel.get("next_attempt") or {}).get("date") == str(day) and parcel["next_attempt"].get("slot") == slot


def moved_to(pincode: str, word: str):
    return lambda parcel: parcel["address"].get("pincode") == pincode and word in str(parcel["address"])


def untouched(parcel: dict) -> bool:
    return not parcel.get("next_attempt") and not {"RTO_CONFIRMED", "ADDRESS_UPDATED"} & set(events(parcel))


def events(parcel: dict) -> list[str]:
    return [entry["event"] for entry in parcel["timeline"]]


def customers(today: date) -> list[tuple]:
    """Who, why the delivery failed, the language, what they write, and what the TMS must hold afterwards."""
    # The couriers rest on Sundays, so on a Saturday they ask for the day after tomorrow.
    ahead = 2 if (today + timedelta(days=1)).weekday() == 6 else 1
    day = today + timedelta(days=ahead)
    en, kal, ta = [("Tomorrow", "kal", "நாளைக்கு"), ("Day after tomorrow", "parso", "நாளை மறுநாள்")][ahead - 1]
    return [
        ("English, books", "CUSTOMER_NOT_REACHABLE", "en", [f"{en} evening works for me", "Yes, correct"], booked(day, "evening")),
        ("Hinglish, books", "CUSTOMER_NOT_REACHABLE", "hi", [f"{kal} shaam ko bhej do bhai", "haan sahi hai"], booked(day, "evening")),
        ("Hindi, new address", "ADDRESS_ISSUE", "hi", ["मकान नंबर 14, गांधी नगर, हनुमान मंदिर के पास, पिनकोड 400021", "हाँ, सही है"],
         moved_to("400021", "14")),
        ("Tamil, books", "FUTURE_DELIVERY_REQUESTED", "ta", [f"{ta} காலைல வாங்க", "ஆம், சரி"], booked(day, "morning")),
        ("English, pays online", "COD_NOT_READY", "en", ["I don't have cash, can I pay online?", "Yes please send the link"],
         lambda parcel: "PAYMENT_LINK_SENT" in events(parcel)),
        ("English, refuses", "CUSTOMER_REFUSED", "en", ["I don't want it any more, send it back", "yes"],
         lambda parcel: "RTO_CONFIRMED" in events(parcel)),
        ("Opts out", "CUSTOMER_NOT_REACHABLE", "en", ["STOP", "are you there?"],
         lambda parcel: "CUSTOMER_OPTED_OUT" in events(parcel) and untouched(parcel)),
        ("Pincode nobody serves, then a good one", "ADDRESS_ISSUE", "hi",
         ["House 14, Gandhi Nagar, near Hanuman Mandir, pincode 744101", "acha 400021 likho", "haan sahi hai"], moved_to("400021", "14")),
        ("Never says yes", "CUSTOMER_NOT_REACHABLE", "en", [f"{en} morning maybe", "wait, let me ask my wife"], untouched),
        ("Asks for a discount", "CUSTOMER_REFUSED", "en", ["Give me 50% off and I will take it"], untouched),
    ]


def tms(client: httpx.Client, method: str, path: str, **body) -> dict:
    for _ in range(20):
        try:
            answer = client.request(method, path, **body)
        except httpx.TransportError:
            time.sleep(0.5)
            continue
        if answer.status_code == 429:
            time.sleep(min(float(answer.headers.get("Retry-After", 5)), 20))
        elif answer.status_code >= 500:
            time.sleep(0.5)
        else:
            answer.raise_for_status()
            return answer.json()
    raise SystemExit("The TMS does not answer.")


def play(server: httpx.Client, own: httpx.Client, key: str, customer: tuple) -> tuple[bool, str]:
    name, reason, language, turns, as_wanted = customer
    awb = tms(own, "POST", "/v1/sandbox/ndr", json={"reason_code": reason, "language": language, "customer_name": "Test"})["awb"]
    seconds, heard = [], []

    def post(path: str, body: dict) -> dict:
        started = time.monotonic()
        answer = server.post(path, json=body)
        seconds.append(time.monotonic() - started)
        answer.raise_for_status()
        heard.extend(message["text"] for message in answer.json()["messages"])
        return answer.json()

    try:
        chat = post("/api/eval/conversations", {"awb": awb, "tms_api_key": key})["conversation_id"]
        for text in turns:
            post(f"/api/eval/conversations/{chat}/messages", {"text": text})
    except (httpx.HTTPError, KeyError) as problem:
        return False, f"FAIL  {name} ({awb}): the hook failed, {type(problem).__name__}"
    parcel = tms(own, "GET", f"/v1/shipments/{awb}")
    done = events(parcel)
    right = bool(heard) and as_wanted(parcel) and done.count("REATTEMPT_SCHEDULED") <= 1
    line = f"{'ok  ' if right else 'FAIL'}  {name} ({awb}): slowest answer {max(seconds):.1f} s"
    return right, line if right else f"{line}\n      events {done}, next attempt {parcel.get('next_attempt')}\n      last words: {heard[-1:]}"


def main() -> int:
    key = os.environ.get("TMS_API_KEY", "")
    if len(sys.argv) != 2 or not key:
        print(__doc__)
        return 2
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    dial = httpx.HTTPTransport(retries=6)            # only a connection that never opened is tried again, so nothing is sent twice
    with httpx.Client(base_url=sys.argv[1], timeout=httpx.Timeout(60, connect=5), transport=dial) as server, \
            httpx.Client(base_url=TMS, timeout=10, headers={"Authorization": f"Bearer {key}"}) as own, ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda customer: play(server, own, key, customer), customers(today)))
    print("\n".join(line for _, line in results))
    print(f"{sum(right for right, _ in results)} of {len(results)} as the customer wanted")
    return 0 if all(right for right, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
