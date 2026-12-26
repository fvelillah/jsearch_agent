import json
import os
from pathlib import Path
from typing import Any, Dict, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CV_PATH = DATA_DIR / "cv.md"
PROFILE_PATH = DATA_DIR / "profile.yaml"
SQLITE_DB_PATH = DATA_DIR / "jobs.db"
QDRANT_STORAGE_PATH = DATA_DIR / "qdrant_storage"
RUNTIME_SETTINGS_PATH = DATA_DIR / "app_settings.json"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Google Gemini (ONLY supported LLM provider in v2)
    GEMINI_AUTH_MODE: str = "api_key"  # "api_key" | "vertex_adc"
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    GEMINI_USE_SEARCH_GROUNDING: bool = False

    # Optional Vertex AI / Application Default Credentials mode
    GOOGLE_GENAI_USE_VERTEXAI: bool = False
    GOOGLE_CLOUD_PROJECT: Optional[str] = None
    GOOGLE_CLOUD_LOCATION: str = "europe-west1"

    # Telegram Notifications
    TELEGRAM_ENABLED: bool = False
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_CHAT_ID: Optional[str] = None

    # WhatsApp Notifications ("callmebot" | "twilio" | "meta")
    WHATSAPP_ENABLED: bool = False
    WHATSAPP_PROVIDER: str = "callmebot"
    WHATSAPP_CALLMEBOT_PHONE: Optional[str] = None
    WHATSAPP_CALLMEBOT_APIKEY: Optional[str] = None
    WHATSAPP_TWILIO_SID: Optional[str] = None
    WHATSAPP_TWILIO_TOKEN: Optional[str] = None
    WHATSAPP_TWILIO_FROM: str = "whatsapp:+14155238886"
    WHATSAPP_TWILIO_TO: Optional[str] = None
    WHATSAPP_META_PHONE_ID: Optional[str] = None
    WHATSAPP_META_TOKEN: Optional[str] = None
    WHATSAPP_META_TO: Optional[str] = None

    # Daily Automated Report Scheduler
    DAILY_REPORT_ENABLED: bool = False
    DAILY_REPORT_TIME: str = "09:00"  # HH:MM (24h)
    DAILY_REPORT_TIMEZONE: str = "Europe/Rome"
    DAILY_REPORT_EUROPE_ONLY: bool = True
    DAILY_REPORT_MIN_SCORE: int = 70
    DAILY_REPORT_AUTO_SWEEP: bool = True

    # Storage
    DATABASE_URL: str = f"sqlite+aiosqlite:///{SQLITE_DB_PATH}"
    SYNC_DATABASE_URL: str = f"sqlite:///{SQLITE_DB_PATH}"
    QDRANT_STORAGE_PATH: str = str(QDRANT_STORAGE_PATH)
    QDRANT_URL: Optional[str] = None

    # Server
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173", "*"]


DATA_DIR.mkdir(parents=True, exist_ok=True)
settings = Settings()

PERSISTABLE_KEYS = [
    "GEMINI_AUTH_MODE",
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "GEMINI_USE_SEARCH_GROUNDING",
    "GOOGLE_CLOUD_PROJECT",
    "GOOGLE_CLOUD_LOCATION",
    "TELEGRAM_ENABLED",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "WHATSAPP_ENABLED",
    "WHATSAPP_PROVIDER",
    "WHATSAPP_CALLMEBOT_PHONE",
    "WHATSAPP_CALLMEBOT_APIKEY",
    "WHATSAPP_TWILIO_SID",
    "WHATSAPP_TWILIO_TOKEN",
    "WHATSAPP_TWILIO_FROM",
    "WHATSAPP_TWILIO_TO",
    "WHATSAPP_META_PHONE_ID",
    "WHATSAPP_META_TOKEN",
    "WHATSAPP_META_TO",
    "DAILY_REPORT_ENABLED",
    "DAILY_REPORT_TIME",
    "DAILY_REPORT_TIMEZONE",
    "DAILY_REPORT_EUROPE_ONLY",
    "DAILY_REPORT_MIN_SCORE",
    "DAILY_REPORT_AUTO_SWEEP",
]


def load_runtime_overrides() -> None:
    """Applies saved UI settings from data/app_settings.json over env defaults."""
    if not RUNTIME_SETTINGS_PATH.exists():
        return
    try:
        saved: Dict[str, Any] = json.loads(RUNTIME_SETTINGS_PATH.read_text(encoding="utf-8"))
        for k, v in saved.items():
            if k in PERSISTABLE_KEYS and v is not None:
                setattr(settings, k, v)
    except Exception:
        pass


def save_runtime_overrides(updates: Dict[str, Any]) -> None:
    """Updates in-memory settings and persists non-empty overrides to data/app_settings.json."""
    current: Dict[str, Any] = {}
    if RUNTIME_SETTINGS_PATH.exists():
        try:
            current = json.loads(RUNTIME_SETTINGS_PATH.read_text(encoding="utf-8"))
        except Exception:
            current = {}

    for k, v in updates.items():
        if k not in PERSISTABLE_KEYS:
            continue
        setattr(settings, k, v)
        current[k] = v

    RUNTIME_SETTINGS_PATH.write_text(json.dumps(current, indent=2), encoding="utf-8")


def mask_secret(val: Optional[str]) -> str:
    if not val:
        return ""
    if len(val) <= 8:
        return "••••"
    return f"{val[:4]}••••{val[-4:]}"


load_runtime_overrides()
