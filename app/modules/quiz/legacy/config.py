"""Settings specific to the inactive legacy quiz-taking flow. Not loaded by the active
app - see README.md in this folder for what's needed to reactivate this module.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class LegacyQuizSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    DATABASE_URL: str = "sqlite:///./legacy_quiz.db"

    AI_PROVIDER: str = "fake"  # fake | gemini | bedrock
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL_ID: str = "gemini-2.5-flash"
    AWS_REGION: str = "us-east-1"
    BEDROCK_MODEL_ID: str = "anthropic.claude-3-sonnet-20240229-v1:0"

    STORAGE_PROVIDER: str = "local"  # local | s3
    LOCAL_STORAGE_PATH: str = "./storage/uploads"
    S3_BUCKET: str = ""

    MAX_UPLOAD_MB: int = 15


@lru_cache
def get_legacy_settings() -> LegacyQuizSettings:
    return LegacyQuizSettings()
