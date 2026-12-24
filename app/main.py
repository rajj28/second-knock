"""The server: one process with the API, the web pages and the background jobs. Start it with: python -m app.main"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

import anyio.to_thread
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app import auth, clock, intake, jobs, safety, store
from app.agent import model
from app.api import chat, desk, hooks, voice, webhook

PAGES = Path(__file__).resolve().parents[1] / "console" / "dist"
MAX_BODY = 64_000           # bytes. The longest thing anybody sends us is a brand's settings
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin",
}
log = logging.getLogger("app")


def log_safely() -> None:
    """Every log line, stack traces included, loses phone numbers, email addresses and keys on its way out."""
    handler = logging.StreamHandler()
    handler.setFormatter(safety.SafeFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)        # it would print every TMS address


@asynccontextmanager
async def lifespan(_app: FastAPI):
    log_safely()
    store.open_db()
    intake.our_tenant()
    model.warm_up()
    # A turn waits for the TMS in a thread. The usual 40 threads would be few if many chats come at once.
    anyio.to_thread.current_default_thread_limiter().total_tokens = 100
    jobs.start()
    yield
    jobs.stop()


app = FastAPI(title="Second Knock", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
for part in (auth, chat, desk, hooks, voice, webhook):
    app.include_router(part.router)


@app.exception_handler(RequestValidationError)
async def not_understood(request: Request, error: RequestValidationError):
    """What is wrong with the request. FastAPI's own answer repeats what was sent, and that can be a TMS key or an address."""
    return JSONResponse({"detail": [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in error.errors()]}, 422)


@app.middleware("http")
async def guard(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > MAX_BODY:
        return JSONResponse({"detail": "That is too long."}, 413)
    started = clock.monotonic()
    response = await call_next(request)
    response.headers.update(HEADERS)
    if request.method != "GET" or response.status_code >= 500:
        path = request.url.path.partition("/webhooks/tms/")         # what comes after it is a secret
        log.info("%s %s%s %s in %d ms", request.method, *path[:2], response.status_code, 1000 * (clock.monotonic() - started))
    return response


@app.get("/api/health")
def health() -> dict:
    """For the host's health check and for the person on call: is the database there, and when did each job last work?"""
    with store.session() as db:
        db.execute(text("SELECT 1"))
    now = clock.now().timestamp()
    return {"ok": True, "seconds_since_job": {name: round(now - at) for name, at in jobs.last_run.items()}}


app.mount("/assets", StaticFiles(directory=PAGES / "assets", check_dir=False))


@app.get("/{path:path}")
def page(path: str) -> FileResponse:
    """The web pages are one app that finds its own way, so every address outside the API gets the same file."""
    if path.startswith("api/") or not (PAGES / "index.html").exists():
        raise HTTPException(404, "Not found.")
    return FileResponse(PAGES / "index.html", headers={"Cache-Control": "no-cache"})


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")), log_config=None, access_log=False)
