import base64
import logging
import traceback
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from app.core.auth import require_poster_api_key
from app.core.config import get_settings
from app.core.rate_limit import POSTER_GENERATE_LIMIT, limiter
from app.modules.poster.schemas import ErrorResponse, GenerateSuccessResponse, ModelsResponse
from app.modules.poster.service import (
    GenerateRequest,
    ModelDeclinedError,
    generate_image_and_thumbnail,
    MODEL_PROFILES,
)

logger = logging.getLogger(__name__)

MAX_INSTRUCTIONS_CHARS = 8000
MAX_FONT_SELECTION_CHARS = 200
MAX_OUTPUT_LANGUAGE_CHARS = 50

router = APIRouter(prefix="/api/v1/poster", tags=["poster"])


def _read_upload_or_none(upload: Optional[UploadFile], max_bytes: int) -> Optional[bytes]:
    """Reads an upload in chunks, aborting as soon as it exceeds the size cap instead
    of buffering an arbitrarily large file into memory before checking its size."""
    if upload is None:
        return None
    chunks = []
    total = 0
    chunk_size = 256 * 1024
    while True:
        chunk = upload.file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file '{upload.filename}' exceeds {max_bytes // (1024 * 1024)}MB limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/models", response_model=ModelsResponse)
async def list_models():
    return {
        "allowed_profiles": list(MODEL_PROFILES.keys()),
        "profiles": {k: {"model": v["model"], "display_name": v["display_name"]} for k, v in MODEL_PROFILES.items()},
        "note": "Use profile=nano_banana for speed; profile=nano_banana_pro for higher-fidelity output.",
    }


@router.post(
    "/generate",
    response_model=GenerateSuccessResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid request (bad type/profile/instructions)."},
        401: {"description": "Missing or invalid X-API-Key header (only if POSTER_API_KEYS is configured)."},
        413: {"description": "An uploaded file exceeds the size limit."},
        422: {"model": ErrorResponse, "description": "Model declined to generate an image for this request (e.g. safety filters)."},
        500: {"model": ErrorResponse, "description": "Generation failed (model error, missing API key, etc.)."},
    },
    dependencies=[Depends(require_poster_api_key)],
)
@limiter.limit(POSTER_GENERATE_LIMIT)
async def generate(
    request: Request,
    instructions: str = Form(..., description="User instructions for the poster/banner"),
    type: str = Form(..., description="banner | poster"),
    output_language: Optional[str] = Form(None, description="Language code like en, ar, ur"),
    font_selection: Optional[str] = Form(None, description="Preferred font name (best-effort)"),
    profile: str = Form("nano_banana", description="nano_banana | nano_banana_pro"),
    logo: Optional[UploadFile] = File(None, description="Optional logo image (PNG/JPG/WebP). SVG not supported."),
    sample: Optional[UploadFile] = File(None, description="Optional sample/reference image (PNG/JPG/WebP)."),
):
    request_id = str(uuid.uuid4())
    settings = get_settings()

    t = type.strip().lower()
    if t not in ("banner", "poster"):
        raise HTTPException(status_code=400, detail="Invalid type. Allowed values: banner, poster")

    p = profile.strip().lower()
    if p not in MODEL_PROFILES:
        raise HTTPException(status_code=400, detail=f"Invalid profile. Allowed values: {list(MODEL_PROFILES.keys())}")

    if not instructions.strip():
        raise HTTPException(status_code=400, detail="instructions is required and cannot be empty.")

    if len(instructions) > MAX_INSTRUCTIONS_CHARS:
        raise HTTPException(status_code=400, detail=f"instructions exceeds {MAX_INSTRUCTIONS_CHARS} character limit.")

    if font_selection and len(font_selection) > MAX_FONT_SELECTION_CHARS:
        raise HTTPException(status_code=400, detail=f"font_selection exceeds {MAX_FONT_SELECTION_CHARS} character limit.")

    if output_language and len(output_language) > MAX_OUTPUT_LANGUAGE_CHARS:
        raise HTTPException(status_code=400, detail=f"output_language exceeds {MAX_OUTPUT_LANGUAGE_CHARS} character limit.")

    try:
        max_asset_bytes = settings.poster_max_asset_bytes
        logo_bytes = _read_upload_or_none(logo, max_asset_bytes)
        sample_bytes = _read_upload_or_none(sample, max_asset_bytes)

        req = GenerateRequest(
            instructions=instructions, type=t, font_selection=font_selection, output_language=output_language,
        )

        result = generate_image_and_thumbnail(req=req, profile=p, logo_bytes=logo_bytes, sample_bytes=sample_bytes)

        image_b64 = base64.b64encode(result["image_bytes"]).decode("utf-8")
        thumb_b64 = base64.b64encode(result["thumb_bytes"]).decode("utf-8")

        response = {
            "success": True,
            "request_id": request_id,
            "message": "Generation successful.",
            "image_base64": image_b64,
            "thumbnail_base64": thumb_b64,
            "meta": result["meta"],
            "warnings": result.get("warnings", []),
            "integration_notes": {
                "render_image": "Use <img src='data:image/jpeg;base64,{image_base64}' />",
                "render_thumbnail": "Use <img src='data:image/jpeg;base64,{thumbnail_base64}' />",
                "recommended_profile": "nano_banana for high volume; nano_banana_pro for higher fidelity text/layout.",
            },
        }
        return JSONResponse(content=response)

    except HTTPException:
        raise
    except ModelDeclinedError as e:
        logger.warning("Model declined request %s: %s", request_id, e)
        raise HTTPException(
            status_code=422,
            detail={
                "success": False,
                "request_id": request_id,
                "message": "Model declined to generate an image for this request.",
                "error": str(e),
                "hint": "Revise the instructions (more descriptive, avoid disallowed content) or try a different profile.",
            },
        )
    except Exception as e:
        err_msg = str(e).strip() or "Unknown server error"
        logger.error("Generation failed for request %s: %s\n%s", request_id, err_msg, traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "request_id": request_id,
                "message": "Generation failed.",
                "error": err_msg,
                "hint": "Try nano_banana if pro model is overloaded, simplify instructions, or try again.",
            },
        )
