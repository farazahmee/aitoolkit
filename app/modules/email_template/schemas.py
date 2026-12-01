import re
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.core.config import get_settings
from app.modules.email_template.constants import (
    DESIGN_COMPLEXITY_IDS,
    DESIGN_STYLE_IDS,
    LANGUAGE_IDS,
    SCENARIO_IDS,
)

DATA_URL_RE = re.compile(r"^data:(image/[a-zA-Z0-9.+-]+|application/[a-zA-Z0-9.+-]+);base64,")


def _decoded_size_bytes(data_url: str) -> int:
    """Estimates the decoded byte size of a base64 data URL's payload without fully
    decoding it, mirroring the size the browser's FileReader-produced file had."""
    payload = data_url.split(",", 1)[1] if "," in data_url else data_url
    padding = len(payload) - len(payload.rstrip("="))
    return (len(payload) * 3) // 4 - padding


def _check_size_limit(data_url: str, label: str) -> None:
    max_bytes = get_settings().email_max_asset_size_bytes
    size = _decoded_size_bytes(data_url)
    if size > max_bytes:
        raise ValueError(
            f"{label} is too large ({size} bytes); the limit is {max_bytes} bytes "
            f"({max_bytes // (1024 * 1024)}MB)."
        )


class AssetIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    type: str = Field(..., min_length=1, max_length=127, description="MIME type, e.g. image/png")
    data: str = Field(..., description="Base64 data URL, e.g. data:image/png;base64,....")

    @field_validator("data")
    @classmethod
    def validate_data_url(cls, v: str) -> str:
        if not DATA_URL_RE.match(v):
            raise ValueError("data must be a base64 data URL starting with 'data:image/...;base64,' or 'data:application/...;base64,'")
        _check_size_limit(v, "asset data")
        return v


class GenerateTemplateRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=200)
    scenario: str = "password-reset"
    custom_scenario_text: Optional[str] = Field(default=None, validate_default=True)
    tone: str = "Professional"
    language: str = "english"
    additional_details: str = ""
    design_style: str = "professional"
    design_complexity: str = "standard"
    logo_base64: Optional[str] = None
    assets: List[AssetIn] = Field(default_factory=list, max_length=20)

    @field_validator("customer_name")
    @classmethod
    def strip_customer_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("customer_name must not be blank")
        return v

    @field_validator("scenario")
    @classmethod
    def validate_scenario(cls, v: str) -> str:
        if v not in SCENARIO_IDS:
            raise ValueError(f"scenario must be one of {sorted(SCENARIO_IDS)}")
        return v

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        if v not in LANGUAGE_IDS:
            raise ValueError(f"language must be one of {sorted(LANGUAGE_IDS)}")
        return v

    @field_validator("design_style")
    @classmethod
    def validate_design_style(cls, v: str) -> str:
        if v not in DESIGN_STYLE_IDS:
            raise ValueError(f"design_style must be one of {sorted(DESIGN_STYLE_IDS)}")
        return v

    @field_validator("design_complexity")
    @classmethod
    def validate_design_complexity(cls, v: str) -> str:
        if v not in DESIGN_COMPLEXITY_IDS:
            raise ValueError(f"design_complexity must be one of {sorted(DESIGN_COMPLEXITY_IDS)}")
        return v

    @field_validator("logo_base64")
    @classmethod
    def validate_logo_base64(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        if not DATA_URL_RE.match(v):
            raise ValueError("logo_base64 must be a base64 data URL starting with 'data:image/...;base64,'")
        _check_size_limit(v, "logo_base64")
        return v

    @field_validator("custom_scenario_text")
    @classmethod
    def validate_custom_scenario_text(cls, v: Optional[str], info) -> Optional[str]:
        if info.data.get("scenario") == "custom" and not (v or "").strip():
            raise ValueError("custom_scenario_text is required when scenario is 'custom'")
        return v


class GenerateTemplateResponse(BaseModel):
    subject: str
    body_html: str
    warnings: List[str] = Field(default_factory=list)


class ConfigResponse(BaseModel):
    scenarios: list
    tones: list
    languages: list
    design_styles: list
    design_complexity: list
