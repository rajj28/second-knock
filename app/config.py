"""All settings come from environment variables. See .env.example for what each one does."""
import os
from dataclasses import dataclass


def _flag(name: str, default: str = "") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


def provider(model: str) -> str:
    """Who runs a model. Sarvam runs open models too, such as gemma4."""
    return {"gemini": "google", "claude": "anthropic"}.get(model.split("-")[0], "sarvam")


@dataclass(frozen=True)
class Settings:
    db_path: str = os.getenv("DB_PATH", "data/second-knock.db")

    tms_base_url: str = os.getenv("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net")
    tms_api_key: str = os.getenv("TMS_API_KEY", "")

    # The two contest test hooks exist only when this is on.
    eval_hooks: bool = _flag("EVAL_HOOKS")

    # Simulated customers answer our messages, because every parcel under our own key is made up.
    simulate: bool = _flag("SIMULATE")

    # The AI that reads messages: Gemma (hosted by Sarvam), Gemini or Claude. Without a key, the word rules read on their own.
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    model: str = os.getenv("MODEL") or ("gemma4" if os.getenv("SARVAM_API_KEY") else "gemini-3.5-flash-lite" if os.getenv("GEMINI_API_KEY") else "claude-opus-5-6")
    model_backup: str = os.getenv("MODEL_BACKUP", "")          # asked when the first one fails, rests or has no calls left
    model_daily_limit_inr: float = float(os.getenv("MODEL_DAILY_LIMIT_INR", "150"))
    model_calls_per_minute: int = int(os.getenv("MODEL_CALLS_PER_MINUTE", "300"))
    model_backup_calls_per_minute: int = int(os.getenv("MODEL_BACKUP_CALLS_PER_MINUTE", "15"))

    public_url: str = os.getenv("PUBLIC_URL", "").rstrip("/")
    client_ip_header: str = os.getenv("CLIENT_IP_HEADER", "")   # the host's proxy puts the visitor's address here
    webhook_secret: str = os.getenv("WEBHOOK_SECRET", "")

    desk_passcode: str = os.getenv("DESK_PASSCODE", "second-knock")
    # All parcels are synthetic, so the sign-in page may hand reviewers the passcode. Turn off for real data.
    show_demo_passcode: bool = _flag("SHOW_DEMO_PASSCODE", "1")
    session_secret: str = os.getenv("SESSION_SECRET", "local-development-only")

    sarvam_api_key: str = os.getenv("SARVAM_API_KEY", "")      # for gemma4, and to read the call aloud; without it the browser does

    twilio_account_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    twilio_auth_token: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    twilio_from: str = os.getenv("TWILIO_FROM", "")
    # Our own test phones, "+91…", with spaces between them. If this is set, no other number is ever rung.
    twilio_only_to: str = os.getenv("TWILIO_ONLY_TO", "")

    @property
    def channel(self) -> str:
        """What we write on the chats that we start ourselves."""
        return "simulated" if self.simulate else "web"

    @property
    def models(self) -> dict[str, int]:
        """The models that we have a key for, in the order we ask them, each with its calls per minute."""
        keys = {"google": self.gemini_api_key, "anthropic": self.anthropic_api_key, "sarvam": self.sarvam_api_key}
        both = {self.model_backup: self.model_backup_calls_per_minute, self.model: self.model_calls_per_minute}
        return {name: both[name] for name in (self.model, self.model_backup) if name and keys[provider(name)]}


settings = Settings()
