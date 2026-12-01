import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.auth import require_email_api_key
from app.core.rate_limit import EMAIL_GENERATE_LIMIT, limiter
from app.modules.email_template.constants import (
    DESIGN_COMPLEXITY,
    DESIGN_STYLES,
    LANGUAGES,
    SCENARIOS,
    TONES,
)
from app.modules.email_template.gemini_client import GeminiGenerationError, generate_template_json
from app.modules.email_template.placeholders import substitute_assets, substitute_logo
from app.modules.email_template.prompt_builder import build_generation_prompt
from app.modules.email_template.schemas import ConfigResponse, GenerateTemplateRequest, GenerateTemplateResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/email-template", tags=["email-template"], dependencies=[Depends(require_email_api_key)])

_SCENARIO_LABELS = {s["id"]: s["label"] for s in SCENARIOS}


@router.get("/config", response_model=ConfigResponse)
async def get_config() -> ConfigResponse:
    """Reference data for building a UI: scenarios, tones, languages, design styles/complexity."""
    return ConfigResponse(
        scenarios=SCENARIOS,
        tones=TONES,
        languages=LANGUAGES,
        design_styles=DESIGN_STYLES,
        design_complexity=DESIGN_COMPLEXITY,
    )


@router.post("/generate", response_model=GenerateTemplateResponse)
@limiter.limit(EMAIL_GENERATE_LIMIT)
async def generate_template(request: Request, req: GenerateTemplateRequest) -> GenerateTemplateResponse:
    if req.scenario == "custom":
        selected_scenario_label = req.custom_scenario_text or ""
    else:
        selected_scenario_label = _SCENARIO_LABELS.get(req.scenario, req.scenario)

    prompt = build_generation_prompt(req, selected_scenario_label)

    try:
        data = await generate_template_json(prompt)
    except GeminiGenerationError as exc:
        logger.error("Template generation failed: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    subject = data.get("subject", "")
    body_html = data.get("bodyHtml", "")

    warnings: list[str] = []

    body_html, logo_warnings = substitute_logo(body_html, req.logo_base64)
    warnings.extend(logo_warnings)

    if req.assets:
        body_html, asset_warnings = substitute_assets(body_html, req.assets)
        warnings.extend(asset_warnings)

    return GenerateTemplateResponse(subject=subject, body_html=body_html, warnings=warnings)
