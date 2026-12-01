from sqlalchemy.orm import Session

from app.modules.quiz.legacy.ai_providers import GenerationRequest, get_ai_provider
from app.modules.quiz.legacy.models import Question, Quiz

VALID_TYPES = {
    "multiple_choice", "true_false", "scenario", "multi_select",
    "spot_the_risk", "safe_or_risky", "best_response",
}


def _normalize_question(raw: dict) -> dict | None:
    q_type = raw.get("type")
    if q_type not in VALID_TYPES:
        return None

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
        "type": q_type,
        "prompt": prompt,
        "context": raw.get("context") or {},
        "options": clean_options,
        "correct_option_ids": correct,
        "explanation": str(raw.get("explanation") or "").strip() or "This choice best reflects good security practice.",
        "category": str(raw.get("category") or "General").strip() or "General",
        "difficulty": raw.get("difficulty") if raw.get("difficulty") in {"easy", "medium", "hard"} else "medium",
    }


def generate_and_persist_quiz(db: Session, quiz: Quiz, source_text: str) -> Quiz:
    quiz.status = "generating"
    quiz.error_message = ""
    db.commit()

    try:
        provider = get_ai_provider()
        request = GenerationRequest(
            title=quiz.title,
            source_text=source_text,
            num_questions=quiz.num_questions,
            difficulty=quiz.difficulty,
            question_styles=quiz.question_styles or [],
            focus_instruction=quiz.focus_instruction or "",
        )
        raw_questions = provider.generate_quiz(request)

        normalized = [n for raw in raw_questions if (n := _normalize_question(raw))]
        if not normalized:
            raise RuntimeError("AI provider did not return any usable questions")

        db.query(Question).filter(Question.quiz_id == quiz.id).delete()
        for idx, q in enumerate(normalized):
            db.add(Question(
                quiz_id=quiz.id, order_index=idx, type=q["type"], prompt=q["prompt"], context=q["context"],
                options=q["options"], correct_option_ids=q["correct_option_ids"], explanation=q["explanation"],
                category=q["category"], difficulty=q["difficulty"],
            ))

        categories = sorted({q["category"] for q in normalized})
        quiz.categories = categories
        quiz.estimated_minutes = max(1, round(len(normalized) * 0.4))
        quiz.status = "ready"
        db.commit()
        db.refresh(quiz)
        return quiz
    except Exception as exc:  # noqa: BLE001
        quiz.status = "failed"
        quiz.error_message = str(exc)
        db.commit()
        raise
