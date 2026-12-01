import asyncio
import json
import logging
from functools import lru_cache
from typing import Any, Dict

from google import genai
from google.genai import types

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class GeminiGenerationError(RuntimeError):
    """Raised when the Gemini API call fails or returns an unusable response."""


@lru_cache
def _get_client() -> genai.Client:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise GeminiGenerationError(
            "GEMINI_API_KEY is not configured on the server. Set it in the environment before "
            "calling the generation endpoint."
        )
    timeout_ms = int(settings.gemini_timeout_seconds * 1000)
    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )


def _extract_json_text(response: Any) -> str:
    text = getattr(response, "text", None)
    if not text:
        raise GeminiGenerationError("No response text returned from the AI model.")
    return text


def _call_gemini_sync(prompt: str) -> str:
    settings = get_settings()
    client = _get_client()
    try:
        response = client.models.generate_content(
            model=settings.email_gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Gemini generation request failed")
        raise GeminiGenerationError(f"Gemini API request failed: {exc}") from exc

    return _extract_json_text(response)


async def generate_template_json(prompt: str) -> Dict[str, Any]:
    """Calls Gemini with the given prompt and returns the parsed JSON object.

    Runs the (synchronous) SDK call in a worker thread so it doesn't block the event loop.
    """
    raw_text = await asyncio.to_thread(_call_gemini_sync, prompt)

    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise GeminiGenerationError(f"AI response was not valid JSON: {exc}") from exc

    if not isinstance(data, dict) or "subject" not in data or "bodyHtml" not in data:
        raise GeminiGenerationError(
            "AI response JSON did not contain the required 'subject' and 'bodyHtml' keys."
        )

    return data
