"""A natural voice for the call in the browser: Sarvam reads our own lines in English, Hindi and Tamil.

Every line is recorded once and kept, so a call with the same words costs nothing. A line holds a brand and a day, never anything
about the customer. No key, a slow answer or an error: the browser reads the line with its own voice.
"""
import base64
import hashlib
import logging
import os
import re
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import httpx
from sqlalchemy import func, select

from app import clock, store
from app.config import settings

log = logging.getLogger(__name__)

API = "https://api.sarvam.ai/text-to-speech"
MODEL = "bulbul:v4-flash"
SPEAKERS = {"en-IN": "simran_en_customer", "hi-IN": "ritu_hi_customer", "ta-IN": "nila_ta_customer"}
INR_PER_CHARACTER = 20 / 10_000
SECONDS = 6
NEW_PER_DAY = 400           # brands times days times languages stay far below this

_pool = ThreadPoolExecutor(4, "voice")
_making: dict[str, Future] = {}
_lock = threading.Lock()


def voiced(lines: list[dict]) -> list[dict]:
    """The same lines, each with the address of its recording. Recordings that we do not have yet are started now."""
    if not settings.sarvam_api_key:
        return lines
    return [{**line, "audio": f"/api/voice/recordings/{_start(line)}.mp3"} for line in lines]


def recording(name: str, wait: float = SECONDS) -> Path | None:
    """The file, after waiting for one that is being made. None if there is none: only our own lines are ever recorded."""
    if not re.fullmatch(r"[0-9a-f]{32}", name):
        return None
    with _lock:
        job = _making.get(name)
    if job:
        try:
            job.result(timeout=wait)
        except TimeoutError:
            return None
    file = _file(name)
    return file if file.exists() else None


def _file(name: str) -> Path:
    return Path(settings.db_path).parent / "voice" / f"{name}.mp3"


def _start(line: dict) -> str:
    name = hashlib.sha256(f"{MODEL}|{SPEAKERS[line['lang']]}|{line['text']}".encode()).hexdigest()[:32]
    with _lock:
        if name not in _making and not _file(name).exists():
            _making[name] = _pool.submit(_record, name, line)
    return name


def _record(name: str, line: dict) -> None:
    started, audio = time.monotonic(), b""
    try:
        if _made_today() >= NEW_PER_DAY:
            raise RuntimeError("enough recordings for today")
        audio = _ask(line)
        file = _file(name)
        file.parent.mkdir(parents=True, exist_ok=True)
        half = file.with_suffix(".part")
        half.write_bytes(audio)
        os.replace(half, file)      # nobody ever gets half a file
        with store.session() as db:
            db.add(store.ModelCall(model=MODEL, cost_inr=len(line["text"]) * INR_PER_CHARACTER,
                                   ms=round(1000 * (time.monotonic() - started))))
    except Exception as error:      # the voice is a comfort: without it the call goes on
        log.warning("voice: %s, so the browser reads this line itself", type(error).__name__)
    finally:
        with _lock:
            _making.pop(name, None)


def _made_today() -> int:
    midnight = clock.now().replace(hour=0, minute=0, second=0, microsecond=0)
    with store.session() as db:
        return db.scalar(select(func.count()).where(store.ModelCall.model == MODEL, store.ModelCall.at >= midnight)) or 0


def _ask(line: dict, *, transport=None) -> bytes:
    body = {"text": line["text"], "language_code": line["lang"], "speaker": SPEAKERS[line["lang"]], "model": MODEL,
            "output_audio_codec": "mp3", "speech_sample_rate": 24000, "enable_preprocessing": True}
    with httpx.Client(timeout=SECONDS, transport=transport) as client:
        answer = client.post(API, json=body, headers={"api-subscription-key": settings.sarvam_api_key})
    answer.raise_for_status()
    audio = base64.b64decode(answer.json()["audios"][0])
    if not audio:
        raise ValueError("an empty recording")
    return audio
