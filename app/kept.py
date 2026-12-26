"""An answer that every open desk page asks for is worked out once, and again as soon as anything has been saved."""
import functools
import threading
from datetime import timedelta

from app import clock, store


def kept(seconds: int):
    """For answers that depend on the database and, by a few seconds more or less, on the time. Callers must not change them."""
    def wrap(work):
        lock, answers = threading.Lock(), {}

        @functools.wraps(work)
        def ask(*args):
            with lock:                          # who comes while it is being worked out waits and gets the same answer
                version, now = store.version(), clock.now()     # read before the work, so nothing saved meanwhile is missed
                known = answers.get(args)
                if known and known[0] == version and timedelta(0) <= now - known[1] < timedelta(seconds=seconds):
                    return known[2]
                answers[args] = version, now, work(*args)
                return answers[args][2]
        return ask
    return wrap
