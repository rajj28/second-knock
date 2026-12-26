"""The database: one SQLite file. Everything the console shows comes from these tables.

Rule for all callers: never keep a session open while talking to the network.
"""
import hashlib
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Index, TypeDecorator, create_engine, event, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app import clock
from app.config import settings


class UtcDateTime(TypeDecorator):
    """SQLite drops the timezone. Put UTC back on the way out."""
    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value else None

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=timezone.utc) if value else None


class Base(DeclarativeBase):
    type_annotation_map = {dict: JSON, list: JSON, datetime: UtcDateTime}


class Tenant(Base):
    """One TMS account: ours, plus one for each key a contest test sends us."""
    __tablename__ = "tenant"
    id: Mapped[str] = mapped_column(primary_key=True)  # start of sha256(key), safe to show
    api_key: Mapped[str]                               # never logged, never sent to a browser
    is_ours: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=lambda: clock.now())


class Brand(Base):
    """What each brand allows. Edited in the console, read on every turn."""
    __tablename__ = "brand"
    name: Mapped[str] = mapped_column(primary_key=True)
    tone: Mapped[str] = mapped_column(default="warm")  # warm | formal
    languages: Mapped[list] = mapped_column(default=lambda: ["en", "hinglish", "hi", "ta"])
    actions: Mapped[list] = mapped_column(default=lambda: ["reattempt", "address", "prepaid", "rto"])
    remind_after_min: Mapped[int] = mapped_column(default=45)
    call_after_min: Mapped[int] = mapped_column(default=45)
    calls_enabled: Mapped[bool] = mapped_column(default=True)
    rollout_percent: Mapped[int] = mapped_column(default=100)  # share of parcels the agent handles


class Ndr(Base):
    """One failed delivery, copied from the TMS."""
    __tablename__ = "ndr"
    id: Mapped[str] = mapped_column(primary_key=True)  # "<tenant>:<ndr_id>"
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenant.id"))
    awb: Mapped[str] = mapped_column(index=True)
    brand: Mapped[str]
    reason: Mapped[str]
    remark: Mapped[str] = mapped_column(default="")
    attempt_no: Mapped[int] = mapped_column(default=1)
    attempted_at: Mapped[Optional[datetime]]
    payment_mode: Mapped[str] = mapped_column(default="COD")
    cod_amount: Mapped[float] = mapped_column(default=0)
    customer_name: Mapped[str] = mapped_column(default="")
    phone: Mapped[str] = mapped_column(default="")
    preferred_language: Mapped[Optional[str]]
    line1: Mapped[str] = mapped_column(default="")
    city: Mapped[str] = mapped_column(default="")
    pincode: Mapped[str] = mapped_column(default="")
    items: Mapped[list] = mapped_column(default=list)
    source: Mapped[str] = mapped_column(default="poll")  # poll | webhook | eval | try
    arm: Mapped[str] = mapped_column(default="agent")    # agent | control (desk works it by hand)
    first_seen_at: Mapped[datetime] = mapped_column(default=lambda: clock.now())
    closed_at: Mapped[Optional[datetime]]


class Conversation(Base):
    __tablename__ = "conversation"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: uuid.uuid4().hex)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenant.id"))
    ndr_id: Mapped[str] = mapped_column(ForeignKey("ndr.id"), index=True)
    awb: Mapped[str]
    channel: Mapped[str] = mapped_column(default="web")  # web | eval | simulated
    language: Mapped[str] = mapped_column(default="en")  # en | hinglish | hi | ta
    # waiting: for the customer. desk: needs a person. closed: ended politely or by return.
    status: Mapped[str] = mapped_column(default="waiting")  # waiting | resolved | desk | closed | opted_out
    human: Mapped[bool] = mapped_column(default=False)      # a desk agent has taken over
    taken_by: Mapped[Optional[str]]                         # and this is who
    state: Mapped[dict] = mapped_column(default=dict)       # app.agent.types.State as JSON
    outcome: Mapped[Optional[str]]
    desk_reason: Mapped[Optional[str]]
    faults: Mapped[list] = mapped_column(default=list)      # simulated TMS faults, "Try it" page only
    created_at: Mapped[datetime] = mapped_column(default=lambda: clock.now())
    last_customer_at: Mapped[Optional[datetime]]
    last_agent_at: Mapped[Optional[datetime]]
    reminded_at: Mapped[Optional[datetime]]
    called_at: Mapped[Optional[datetime]]
    resolved_at: Mapped[Optional[datetime]]


class Message(Base):
    __tablename__ = "message"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversation.id"), index=True)
    sender: Mapped[str]  # customer | agent | desk
    text: Mapped[str]
    why: Mapped[dict] = mapped_column(default=dict)  # customer: what we read and decided. agent: which text
    at: Mapped[datetime] = mapped_column(default=lambda: clock.now())


class Event(Base):
    """The per-parcel timeline. Rows are only ever added."""
    __tablename__ = "event"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[str]
    awb: Mapped[str] = mapped_column(index=True)
    conversation_id: Mapped[Optional[str]] = mapped_column(index=True)
    kind: Mapped[str]
    detail: Mapped[dict] = mapped_column(default=dict)
    at: Mapped[datetime] = mapped_column(default=lambda: clock.now())


class TmsWrite(Base):
    """A change we want in the TMS, saved before it is sent and settled after it is checked."""
    __tablename__ = "tms_write"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[str]
    ndr_id: Mapped[str] = mapped_column(ForeignKey("ndr.id"), index=True)
    awb: Mapped[str]
    conversation_id: Mapped[Optional[str]] = mapped_column(index=True)
    kind: Mapped[str]     # reattempt | address | prepaid | rto | opt_out
    payload: Mapped[dict] = mapped_column(default=dict)
    key: Mapped[str] = mapped_column(unique=True)            # sent as Idempotency-Key
    status: Mapped[str] = mapped_column(default="planned")   # planned | unclear | confirmed | rejected | superseded
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[Optional[str]]
    reply: Mapped[dict] = mapped_column(default=dict)
    by: Mapped[str] = mapped_column(default="agent")         # agent | desk
    created_at: Mapped[datetime] = mapped_column(default=lambda: clock.now())
    settled_at: Mapped[Optional[datetime]]
    told: Mapped[bool] = mapped_column(default=False)    # the customer knows how it ended
    compared: Mapped[Optional[str]]                      # same | moved | double, see audit.py. Empty: not compared yet


# The rule couriers care about most, enforced by the database itself:
# one failed delivery can have only one live re-attempt.
Index("one_live_reattempt_per_ndr", TmsWrite.ndr_id, unique=True,
      sqlite_where=text("kind = 'reattempt' AND status IN ('planned', 'unclear', 'confirmed')"))


class Call(Base):
    __tablename__ = "call"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: uuid.uuid4().hex)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversation.id"), index=True)
    carrier: Mapped[str]                                    # browser | twilio
    status: Mapped[str] = mapped_column(default="ringing")  # ringing | answered | done | missed | failed
    offer: Mapped[dict] = mapped_column(default=dict)       # {"date", "slot"} read out on the call
    pressed: Mapped[str] = mapped_column(default="")
    provider_id: Mapped[Optional[str]]
    created_at: Mapped[datetime] = mapped_column(default=lambda: clock.now())
    ended_at: Mapped[Optional[datetime]]


class OptOut(Base):
    """People who said STOP. Checked before any message goes out."""
    __tablename__ = "opt_out"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[str]
    who: Mapped[str] = mapped_column(index=True)  # hash of the phone number, or the AWB for sandbox parcels
    at: Mapped[datetime] = mapped_column(default=lambda: clock.now())


class ModelCall(Base):
    """One row per AI call, so cost is measured and not estimated."""
    __tablename__ = "model_call"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[Optional[str]] = mapped_column(index=True)
    model: Mapped[str]
    ok: Mapped[bool] = mapped_column(default=True)
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cost_inr: Mapped[float] = mapped_column(default=0)
    ms: Mapped[int] = mapped_column(default=0)
    at: Mapped[datetime] = mapped_column(default=lambda: clock.now())


class SavedCase(Base):
    """A real conversation the desk corrected, kept as a test the agent must pass from then on."""
    __tablename__ = "saved_case"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    reason: Mapped[str]
    language: Mapped[str]
    turns: Mapped[list] = mapped_column(default=list)
    expected: Mapped[dict] = mapped_column(default=dict)
    conversation_id: Mapped[Optional[str]]
    created_at: Mapped[datetime] = mapped_column(default=lambda: clock.now())


_make_session = sessionmaker(expire_on_commit=False)
_watch: dict = {"opened": 0, "connection": None}
_watch_lock = threading.Lock()


def open_db(path: str = settings.db_path, scratch: bool = False) -> None:
    """Create the file and tables if needed, and point every session at it. scratch: a test database, which a power cut may destroy."""
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False, "timeout": 10},
                           hide_parameters=True)            # or an error would print what a customer wrote

    @event.listens_for(engine, "connect")
    def _pragmas(connection, _record):
        connection.execute("PRAGMA journal_mode = WAL")   # readers do not block the writer
        connection.execute("PRAGMA foreign_keys = ON")
        if scratch:                                      # else every commit waits for the disk: a saved booking must stay saved
            connection.execute("PRAGMA synchronous = OFF")

    Base.metadata.create_all(engine)
    _make_session.configure(bind=engine)
    _watch_file(path)


def _watch_file(path: str | None) -> None:
    with _watch_lock:
        if _watch["connection"]:
            _watch["connection"].close()
        _watch["opened"] += 1
        _watch["connection"] = sqlite3.connect(path, check_same_thread=False) if path and path != ":memory:" else None


def version() -> tuple[int, int]:
    """Another value as soon as anybody has saved anything. SQLite tells this to a connection that never writes itself."""
    with _watch_lock:
        if not _watch["connection"]:
            _watch["opened"] += 1               # nothing to ask, so nothing counts as unchanged
            return _watch["opened"], 0
        return _watch["opened"], _watch["connection"].execute("PRAGMA data_version").fetchone()[0]


def close_db() -> None:
    """Let go of the file, so that a scratch database can be deleted on Windows too."""
    _watch_file(None)
    if engine := _make_session.kw.get("bind"):
        engine.dispose()


@contextmanager
def session() -> Iterator[Session]:
    """One short transaction: commits at the end, rolls back on any error."""
    db = _make_session()
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def tenant_id_for(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()[:12]


def identity(phone: str, awb: str) -> str:
    """Who a STOP counts for: the phone number, as a hash. Sandbox parcels (DLVS...) all share one number, so there it is the parcel."""
    return awb if awb.startswith("DLVS") or not phone else hashlib.sha256(phone.encode()).hexdigest()


def opted_out(db: Session, tenant_id: str, phone: str, awb: str) -> bool:
    who = [awb, hashlib.sha256(phone.encode()).hexdigest()]
    return db.scalars(select(OptOut.id).where(OptOut.tenant_id == tenant_id, OptOut.who.in_(who))).first() is not None


def default_brand(name: str = "") -> Brand:
    """The settings a brand has until somebody changes them. Not saved."""
    defaults = {c.name: c.default for c in Brand.__table__.columns if c.default is not None}
    return Brand(name=name, **{key: d.arg(None) if d.is_callable else d.arg for key, d in defaults.items()})


def log_event(db: Session, tenant_id: str, awb: str, kind: str, conversation_id: str | None = None, /, **detail) -> None:
    """The slash keeps the first five arguments by position, so a detail may also be called "kind"."""
    db.add(Event(tenant_id=tenant_id, awb=awb, kind=kind, conversation_id=conversation_id, detail=detail))
