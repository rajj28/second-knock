"""All settings come from environment variables. See .env.example for what each one does."""
import os
from dataclasses import dataclass


def _flag(name: str, default: str = "") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    db_path: str = os.getenv("DB_PATH", "data/second-knock.db")

    tms_base_url: str = os.getenv("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net")
    tms_api_key: str = os.getenv("TMS_API_KEY", "")

    # The two contest test hooks exist only when this is on.
    eval_hooks: bool = _flag("EVAL_HOOKS")

    # Without an Anthropic key the rules reader does the reading on its own.
    model: str = os.getenv("MODEL", "claude-opus-5-6")
    model_enabled: bool = bool(os.getenv("ANTHROPIC_API_KEY"))
    model_daily_limit_inr: float = float(os.getenv("MODEL_DAILY_LIMIT_INR", "150"))

    public_url: str = os.getenv("PUBLIC_URL", "").rstrip("/")
    client_ip_header: str = os.getenv("CLIENT_IP_HEADER", "")   # the host's proxy puts the visitor's address here
    webhook_secret: str = os.getenv("WEBHOOK_SECRET", "")

    desk_passcode: str = os.getenv("DESK_PASSCODE", "second-knock")
    # All parcels are synthetic, so the sign-in page may hand reviewers the passcode. Turn off for real data.
    show_demo_passcode: bool = _flag("SHOW_DEMO_PASSCODE", "1")
    session_secret: str = os.getenv("SESSION_SECRET", "local-development-only")

    twilio_account_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    twilio_auth_token: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    twilio_from: str = os.getenv("TWILIO_FROM", "")


settings = Settings()
