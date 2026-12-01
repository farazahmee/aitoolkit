from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Single source of runtime configuration for every module, sourced from environment
    variables / a local .env file. Grouped by module with a shared block on top.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # ---- Shared ----
    environment: str = "local"
    enable_docs: bool = True
    cors_origins: str = "*"

    # Interactive docs (/docs, /redoc, /openapi.json). Keep enabled while frontend/backend
    # teams are integrating; disable once integration is finished if the deployment is
    # otherwise public-facing.
    max_request_body_bytes: int = 150 * 1024 * 1024

    rate_limit_enabled: bool = True
    rate_limit_default: str = "60/minute"

    # ---- Gemini (shared credential, per-module model where relevant) ----
    gemini_api_key: str = ""
    gemini_timeout_seconds: float = 120.0

    # ---- Quiz module ----
    quiz_api_keys: str = ""
    quiz_gemini_model: str = "gemini-2.5-flash"
    quiz_rate_limit_generate: str = "10/minute"
    quiz_max_upload_mb: int = 15
    quiz_max_documents: int = 10

    # ---- Poster module ----
    poster_api_keys: str = ""
    poster_rate_limit_generate: str = "10/minute"
    poster_max_asset_bytes: int = 2 * 1024 * 1024

    # ---- Email template module ----
    email_api_keys: str = ""
    email_gemini_model: str = "gemini-3.1-pro-preview"
    email_rate_limit_generate: str = "10/minute"
    email_max_asset_size_bytes: int = 5 * 1024 * 1024

    @property
    def allowed_cors_origins(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def _keys(self, raw: str) -> List[str]:
        return [k.strip() for k in raw.split(",") if k.strip()]

    @property
    def quiz_allowed_api_keys(self) -> List[str]:
        return self._keys(self.quiz_api_keys)

    @property
    def poster_allowed_api_keys(self) -> List[str]:
        return self._keys(self.poster_api_keys)

    @property
    def email_allowed_api_keys(self) -> List[str]:
        return self._keys(self.email_api_keys)


@lru_cache
def get_settings() -> Settings:
    return Settings()
