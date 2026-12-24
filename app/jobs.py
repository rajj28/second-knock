"""Background work. Each job has its own thread, so a slow one does not hold up the others."""
import logging
import threading
from contextlib import nullcontext

from app import audit, clock, demo, followup, intake, simulate
from app.agent import turn
from app.tms import client as tms
from app.tms import writer

log = logging.getLogger(__name__)
_stop = threading.Event()
last_run: dict[str, float] = {}         # job -> when it last finished without an error, for the health page


def settle() -> None:
    """Finish the writes a slow TMS or a restart has left open, then tell those customers how it ended."""
    writer.finish_unsettled()
    turn.tell_settled()


# name, seconds between two runs, what to do
JOBS = [("settle", 10, settle), ("follow-ups", 20, followup.tick), ("contact", 60, intake.start_waiting),
        ("poll", 300, intake.poll), ("webhook", 600, intake.listen), ("compare", 120, audit.run),
        ("new test failure", 180, simulate.new_failure), ("simulated customers", 10, simulate.answer),
        ("open demo", 300, demo.tidy)]


def run(name: str, work) -> None:
    # Settling keeps a promise to a customer, so it may use every request. All other jobs leave room for people.
    share = nullcontext() if name == "settle" else tms.in_background()
    try:
        with share:
            work()
        last_run[name] = clock.now().timestamp()
    except Exception as error:          # it runs again soon. Only the type: the text could hold customer details
        log.warning("job %s failed: %s", name, type(error).__name__)


def _run_forever(name: str, seconds: int, work) -> None:
    while not _stop.is_set():
        run(name, work)
        _stop.wait(seconds)


def start() -> None:
    _stop.clear()
    for job in JOBS:
        threading.Thread(target=_run_forever, args=job, name=job[0], daemon=True).start()


def stop() -> None:
    _stop.set()
