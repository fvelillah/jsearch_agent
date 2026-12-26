import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CV_PATH = DATA_DIR / "cv.md"
PROFILE_PATH = DATA_DIR / "profile.yaml"
SQLITE_DB_PATH = DATA_DIR / "jobs.db"
QDRANT_STORAGE_PATH = DATA_DIR / "qdrant_storage"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # API Keys
    GEMINI_API_KEY: Optional[str] = None
    DEEPSEEK_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None

    # Local Ollama config
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    DEFAULT_LOCAL_MODEL: str = "qwen2.5:3b"
    DEFAULT_LOCAL_EMBED_MODEL: str = "nomic-embed-text"

    # Active runtime routing
    ACTIVE_PROVIDER: str = "hybrid"  # "local", "api", "hybrid"
    ACTIVE_MODEL_NAME: str = "gemini-3.5-flash"

    # Database & Vector DB
    DATABASE_URL: str = f"sqlite+aiosqlite:///{SQLITE_DB_PATH}"
    SYNC_DATABASE_URL: str = f"sqlite:///{SQLITE_DB_PATH}"
    QDRANT_STORAGE_PATH: str = str(QDRANT_STORAGE_PATH)
    QDRANT_URL: Optional[str] = None  # If set, connects to remote/container Qdrant, else uses embedded path

    # Application settings
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173", "*"]


settings = Settings()
DATA_DIR.mkdir(parents=True, exist_ok=True)
