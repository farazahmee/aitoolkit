import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from app.core.auth import require_quiz_api_key
from app.core.config import get_settings
from app.core.rate_limit import QUIZ_GENERATE_LIMIT, limiter
from app.modules.quiz.document_parser import extract_text
from app.modules.quiz.gemini_client import QuizGenerationError, generate_questions
from app.modules.quiz.schemas import (
    SUPPORTED_QUESTION_TYPES,
    PLANNED_QUESTION_TYPES,
    GenerateQuizResponse,
    GeneratedQuestion,
    OptionOut,
    QuestionTypeInfo,
    QuestionTypesResponse,
)

router = APIRouter(prefix="/api/v1/quiz", tags=["quiz"], dependencies=[Depends(require_quiz_api_key)])


@router.get("/question-types", response_model=QuestionTypesResponse)
async def question_types():
    types = [QuestionTypeInfo(id=t, label=t.replace("_", " ").title(), available=True) for t in SUPPORTED_QUESTION_TYPES]
    types += [QuestionTypeInfo(id=t, label=t.replace("_", " ").title(), available=False) for t in PLANNED_QUESTION_TYPES]
    return QuestionTypesResponse(question_types=types)


def _normalize_question(raw: dict) -> dict | None:
    options = raw.get("options") or []
    clean_options = []
    for i, opt in enumerate(options):
        opt_id = str(opt.get("id") or chr(97 + i))
        label = str(opt.get("label") or "").strip()
        if not label:
            continue
        clean_options.append({"id": opt_id, "label": label})
    if len(clean_options) < 2:
        return None

    option_ids = {o["id"] for o in clean_options}
    correct = [str(c) for c in (raw.get("correct_option_ids") or []) if str(c) in option_ids]
    if not correct:
        return None

    prompt = str(raw.get("prompt") or "").strip()
    if not prompt:
        return None

    return {
        "type": "multiple_choice",
        "prompt": prompt,
        "options": clean_options,
        "correct_option_ids": correct,
        "explanation": str(raw.get("explanation") or "").strip() or "This choice best reflects the policy requirement.",
        "category": str(raw.get("category") or "General").strip() or "General",
        "difficulty": raw.get("difficulty") if raw.get("difficulty") in {"easy", "medium", "hard"} else "medium",
        "source_document": str(raw.get("source_document") or "").strip() or None,
    }


@router.post("/generate", response_model=GenerateQuizResponse)
@limiter.limit(QUIZ_GENERATE_LIMIT)
async def generate_quiz(
    request: Request,
    documents: list[UploadFile] = File(..., description="One or more policy documents (PDF/DOCX/PPTX/TXT/MD)"),
    num_questions: int = Form(10, ge=1, le=50, description="Total number of questions to generate, pooled across all documents"),
    difficulty: str = Form("mixed", description="easy | medium | hard | mixed"),
    question_types: list[str] = Form(
        default=["multiple_choice"],
        description="Question types to generate. Only 'multiple_choice' is available today.",
    ),
    focus_instruction: str = Form("", description="Optional free-text guidance for the quiz author (not shown to learners)"),
):
    settings = get_settings()

    if len(documents) > settings.quiz_max_documents:
        raise HTTPException(status_code=400, detail=f"Too many documents; max is {settings.quiz_max_documents}")

    unsupported = sorted(set(question_types) - set(SUPPORTED_QUESTION_TYPES))
    if unsupported:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported question_types: {unsupported}. Supported now: {SUPPORTED_QUESTION_TYPES}. "
                f"Planned (not yet available): {PLANNED_QUESTION_TYPES}."
            ),
        )

    if difficulty not in {"easy", "medium", "hard", "mixed"}:
        raise HTTPException(status_code=400, detail="difficulty must be one of easy, medium, hard, mixed")

    max_bytes = settings.quiz_max_upload_mb * 1024 * 1024
    sections: list[str] = []
    filenames: list[str] = []

    for doc in documents:
        content = await doc.read()
        if not content:
            raise HTTPException(status_code=400, detail=f"Uploaded file '{doc.filename}' is empty")
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File '{doc.filename}' exceeds the {settings.quiz_max_upload_mb}MB upload limit",
            )

        text = extract_text(doc.filename, content)
        if text.strip():
            sections.append(f"===== Document: {doc.filename} =====\n{text}")
            filenames.append(doc.filename)

    if not sections:
        raise HTTPException(status_code=400, detail="Could not extract any text from the uploaded documents")

    labeled_source_text = "\n\n".join(sections)

    try:
        raw_questions = generate_questions(
            labeled_source_text=labeled_source_text,
            num_questions=num_questions,
            difficulty=difficulty,
            focus_instruction=focus_instruction,
        )
    except QuizGenerationError as exc:
        raise HTTPException(status_code=502, detail=f"Quiz generation failed: {exc}") from exc

    warnings: list[str] = []
    questions: list[GeneratedQuestion] = []
    for raw in raw_questions:
        normalized = _normalize_question(raw)
        if not normalized:
            continue
        questions.append(
            GeneratedQuestion(
                id=str(uuid.uuid4()),
                type=normalized["type"],
                prompt=normalized["prompt"],
                options=[OptionOut(**o) for o in normalized["options"]],
                correct_option_ids=normalized["correct_option_ids"],
                explanation=normalized["explanation"],
                category=normalized["category"],
                difficulty=normalized["difficulty"],
                source_document=normalized["source_document"],
            )
        )

    if not questions:
        raise HTTPException(status_code=502, detail="AI provider did not return any usable questions")

    if len(questions) < num_questions:
        warnings.append(f"Requested {num_questions} questions but only {len(questions)} usable questions were generated.")

    return GenerateQuizResponse(questions=questions, documents_used=filenames, warnings=warnings)
