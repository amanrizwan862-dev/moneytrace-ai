from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MONEYTRACE_", env_file=BACKEND_ROOT / ".env", extra="ignore"
    )

    database_url: str = f"sqlite:///{PROJECT_ROOT.joinpath('data', 'moneytrace.sqlite3').as_posix()}"
    cookie_secure: bool = False

    gemini_api_key: SecretStr | None = None
    gemini_model: str = ""
    gemini_allow_external: bool = False
