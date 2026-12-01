import json
from functools import lru_cache

from app.core.config import get_settings
from app.modules.quiz.prompt import QUESTION_JSON_SCHEMA, SYSTEM_INSTRUCTIONS, build_user_prompt


class QuizGenerationError(RuntimeError):
    """Raised when the Gemini API call fails or returns an unusable response."""


@lru_cache
def _get_client():
    settings = get_settings()
    if not settings.gemini_api_key:
        raise QuizGenerationError(
            "GEMINI_API_KEY is not configured on the server. Set it in the environment before "
            "calling the generate endpoint."
        )
    from google import genai
    from google.genai import types

    timeout_ms = int(settings.gemini_timeout_seconds * 1000)
    return genai.Client(api_key=settings.gemini_api_key, http_options=types.HttpOptions(timeout=timeout_ms))


def generate_questions(
    labeled_source_text: str,
    num_questions: int,
    difficulty: str,
    focus_instruction: str = "",
) -> list[dict]:
    from google.genai import types

    settings = get_settings()
    client = _get_client()

    user_prompt = build_user_prompt(
        labeled_source_text=labeled_source_text,
        num_questions=num_questions,
        difficulty=difficulty,
        focus_instruction=focus_instruction,
    )

    try:
        response = client.models.generate_content(
            model=settings.quiz_gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTIONS,
                response_mime_type="application/json",
                response_schema=QUESTION_JSON_SCHEMA,
                temperature=0.7,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        raise QuizGenerationError(f"Gemini API request failed: {exc}") from exc

    if not response.text:
        raise QuizGenerationError("No response text returned from the AI model.")

    try:
        data = json.loads(response.text)
    except json.JSONDecodeError as exc:
        raise QuizGenerationError(f"AI response was not valid JSON: {exc}") from exc

    questions = data.get("questions", [])
    if not questions:
        raise QuizGenerationError("Gemini returned no questions")
    return questions
