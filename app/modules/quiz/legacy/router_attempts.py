import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import require_quiz_api_key
from app.modules.quiz.legacy.database import get_db
from app.modules.quiz.legacy.models import Quiz, Question, Attempt, AnswerRecord
from app.modules.quiz.legacy.schemas import (
    AttemptOut, NextQuestionOut, QuestionPublicOut, AnswerSubmit, AnswerResult,
    ResultsOut, CategoryBreakdown,
)

router = APIRouter(prefix="/api/v1/quiz/legacy", tags=["quiz-legacy"], dependencies=[Depends(require_quiz_api_key)])


@router.post("/quizzes/{quiz_id}/attempts", response_model=AttemptOut)
def start_attempt(quiz_id: str, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    if quiz.status != "ready":
        raise HTTPException(status_code=400, detail="Quiz is not ready to be taken yet")

    question_count = db.query(Question).filter(Question.quiz_id == quiz_id).count()
    if question_count == 0:
        raise HTTPException(status_code=400, detail="Quiz has no questions")

    attempt = Attempt(quiz_id=quiz_id)
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


def _question_to_public(question: Question, total: int) -> QuestionPublicOut:
    return QuestionPublicOut(
        id=question.id, order_index=question.order_index, total_questions=total, type=question.type,
        prompt=question.prompt, context=question.context, options=question.options,
        category=question.category, difficulty=question.difficulty,
    )


@router.get("/attempts/{attempt_id}/next-question", response_model=NextQuestionOut)
def next_question(attempt_id: str, db: Session = Depends(get_db)):
    attempt = db.get(Attempt, attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")

    questions = db.query(Question).filter(Question.quiz_id == attempt.quiz_id).order_by(Question.order_index).all()

    if attempt.status == "completed" or attempt.current_index >= len(questions):
        return NextQuestionOut(completed=True, question=None)

    q = questions[attempt.current_index]
    return NextQuestionOut(completed=False, question=_question_to_public(q, len(questions)))


@router.post("/attempts/{attempt_id}/answers", response_model=AnswerResult)
def submit_answer(attempt_id: str, payload: AnswerSubmit, db: Session = Depends(get_db)):
    attempt = db.get(Attempt, attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if attempt.status == "completed":
        raise HTTPException(status_code=400, detail="Attempt is already completed")

    questions = db.query(Question).filter(Question.quiz_id == attempt.quiz_id).order_by(Question.order_index).all()
    if attempt.current_index >= len(questions):
        raise HTTPException(status_code=400, detail="No more questions in this attempt")

    current_question = questions[attempt.current_index]
    if payload.question_id != current_question.id:
        raise HTTPException(status_code=400, detail="This is not the current question for this attempt")

    already = db.query(AnswerRecord).filter(
        AnswerRecord.attempt_id == attempt_id, AnswerRecord.question_id == current_question.id
    ).first()
    if already:
        raise HTTPException(status_code=400, detail="Question already answered")

    selected = set(payload.selected_option_ids)
    correct_set = set(current_question.correct_option_ids)
    is_correct = selected == correct_set

    record = AnswerRecord(
        attempt_id=attempt_id, question_id=current_question.id,
        selected_option_ids=list(selected), correct=is_correct,
    )
    db.add(record)

    attempt.current_index += 1
    if is_correct:
        attempt.correct_count += 1

    attempt_complete = attempt.current_index >= len(questions)
    if attempt_complete:
        attempt.status = "completed"
        attempt.completed_at = dt.datetime.utcnow()
        attempt.score_percent = round((attempt.correct_count / len(questions)) * 100, 1) if questions else 0.0
        quiz = db.get(Quiz, attempt.quiz_id)
        attempt.passed = attempt.score_percent >= (quiz.passing_score if quiz else 80)

    db.commit()

    return AnswerResult(
        correct=is_correct, correct_option_ids=list(correct_set), explanation=current_question.explanation,
        attempt_complete=attempt_complete, next_index=attempt.current_index if not attempt_complete else None,
    )


@router.get("/attempts/{attempt_id}/results", response_model=ResultsOut)
def get_results(attempt_id: str, db: Session = Depends(get_db)):
    attempt = db.get(Attempt, attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if attempt.status != "completed":
        raise HTTPException(status_code=400, detail="Attempt is not completed yet")

    quiz = db.get(Quiz, attempt.quiz_id)
    questions = {q.id: q for q in db.query(Question).filter(Question.quiz_id == attempt.quiz_id).all()}
    answers = db.query(AnswerRecord).filter(AnswerRecord.attempt_id == attempt_id).all()

    category_stats: dict[str, dict[str, int]] = {}
    review = []
    for ans in sorted(answers, key=lambda a: questions[a.question_id].order_index):
        q = questions[ans.question_id]
        stats = category_stats.setdefault(q.category, {"correct": 0, "total": 0})
        stats["total"] += 1
        if ans.correct:
            stats["correct"] += 1
        review.append({
            "question_id": q.id, "type": q.type, "prompt": q.prompt, "context": q.context, "options": q.options,
            "category": q.category, "selected_option_ids": ans.selected_option_ids,
            "correct_option_ids": q.correct_option_ids, "correct": ans.correct, "explanation": q.explanation,
        })

    breakdown = [
        CategoryBreakdown(
            category=cat, correct=s["correct"], total=s["total"],
            percent=round((s["correct"] / s["total"]) * 100, 1) if s["total"] else 0.0,
        )
        for cat, s in category_stats.items()
    ]
    breakdown.sort(key=lambda b: b.percent, reverse=True)

    strengths = [b.category for b in breakdown if b.percent >= 80]
    improvement_areas = [b.category for b in breakdown if b.percent < 80]

    return ResultsOut(
        attempt_id=attempt.id, quiz_id=attempt.quiz_id, quiz_title=quiz.title if quiz else "",
        score_percent=attempt.score_percent, correct_count=attempt.correct_count, total_questions=len(questions),
        passed=attempt.passed, passing_score=quiz.passing_score if quiz else 80,
        strengths=strengths, improvement_areas=improvement_areas, category_breakdown=breakdown, review=review,
    )
