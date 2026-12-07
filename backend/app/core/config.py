from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values, set_key
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = ROOT_DIR / "backend"
PROMPTS_DIR = ROOT_DIR / "prompts"
UPLOADS_DIR = ROOT_DIR / "uploads"
LOGOS_DIR = UPLOADS_DIR / "logos"
SECRETS_DIR = ROOT_DIR / "secrets"
ENV_FILE_PATH = ROOT_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    app_name: str = "Backlink Content Studio"
    ai_provider: str = "openai"
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_text_model: str = "gpt-4o-mini"
    openai_image_model: str = "dall-e-3"
    default_storage_path: str = r"D:\Backlink_Content"
    firebase_enabled: bool = False
    google_application_credentials: str = ""
    firebase_credentials_path: str = ""
    firebase_project_id: str = ""
    firebase_storage_bucket: str = ""
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_origin: str = "http://localhost:5173"
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'backlink_studio.db').as_posix()}"

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


def ensure_runtime_directories() -> None:
    """Create local project runtime directories (not output storage)."""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    LOGOS_DIR.mkdir(parents=True, exist_ok=True)
    PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)


def get_env_api_key(env_var_name: str = "OPENAI_API_KEY") -> str:
    """Read API key from .env or process environment without storing it in SQLite."""
    if ENV_FILE_PATH.exists():
        values = dotenv_values(ENV_FILE_PATH)
        file_val = (values.get(env_var_name) or "").strip()
        if file_val:
            os.environ[env_var_name] = file_val
            return file_val
    return os.environ.get(env_var_name, "").strip()


def is_valid_configured_api_key(key: str) -> bool:
    """Return True if key is non-empty and not an example placeholder."""
    clean = (key or "").strip()
    if not clean:
        return False
    lowered = clean.lower()
    if (
        "your-actual" in lowered
        or "your-key" in lowered
        or "your-openai" in lowered
        or clean in {"sk-...", "sk-your-openai-key"}
    ):
        return False
    return True


def mask_api_key(key: str) -> str:
    """Return a masked representation of an API key for UI display."""
    clean = (key or "").strip()
    if not is_valid_configured_api_key(clean):
        return ""
    if len(clean) <= 8:
        return "*" * len(clean)
    return f"{clean[:4]}...{clean[-4:]}"


def persist_env_setting(key_name: str, value: Optional[str]) -> None:
    """Safely persist a configuration value to .env and process environment."""
    if value is None:
        return
    if not ENV_FILE_PATH.exists():
        example_path = ROOT_DIR / ".env.example"
        if example_path.exists():
            ENV_FILE_PATH.write_text(example_path.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            ENV_FILE_PATH.write_text("", encoding="utf-8")
    set_key(str(ENV_FILE_PATH), key_name, value)
    os.environ[key_name] = value
    get_settings.cache_clear()
