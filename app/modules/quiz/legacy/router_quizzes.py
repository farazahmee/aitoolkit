from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import require_quiz_api_key
from app.modules.quiz.legacy.config import get_legacy_settings
from app.modules.quiz.legacy.database import get_db
from app.modules.quiz.legacy.models import Quiz, Document, Question
from app.modules.quiz.legacy.schemas import (
    QuizCreate, QuizConfigure, QuizOut, QuizSummaryOut, DocumentOut, QuestionAdminOut,
)
from app.modules.quiz.document_parser import extract_text
from app.modules.quiz.legacy.storage import get_storage
from app.modules.quiz.legacy.quiz_generator_service import generate_and_persist_quiz

router = APIRouter(prefix="/api/v1/quiz/legacy/quizzes", tags=["quiz-legacy"], dependencies=[Depends(require_quiz_api_key)])


def _to_summary(db: Session, quiz: Quiz) -> QuizSummaryOut:
    question_count = db.query(func.count(Question.id)).filter(Question.quiz_id == quiz.id).scalar() or 0
    document_count = db.query(func.count(Document.id)).filter(Document.quiz_id == quiz.id).scalar() or 0
    interactive_types = db.query(func.count(func.distinct(Question.type))).filter(
        Question.quiz_id == quiz.id
    ).scalar() or 0
    return QuizSummaryOut(
        **QuizOut.model_validate(quiz).model_dump(),
        question_count=question_count,
        document_count=document_count,
        interactive_type_count=interactive_types,
    )


@router.post("", response_model=QuizOut)
def create_quiz(payload: QuizCreate, db: Session = Depends(get_db)):
    quiz = Quiz(title=payload.title)
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return quiz


@router.get("", response_model=list[QuizSummaryOut])
def list_quizzes(limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 200))
    offset = max(0, offset)
    quizzes = db.query(Quiz).order_by(Quiz.created_at.desc()).offset(offset).limit(limit).all()
    return [_to_summary(db, q) for q in quizzes]


@router.get("/{quiz_id}", response_model=QuizSummaryOut)
def get_quiz(quiz_id: str, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return _to_summary(db, quiz)


@router.patch("/{quiz_id}", response_model=QuizOut)
def configure_quiz(quiz_id: str, payload: QuizConfigure, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    if payload.title:
        quiz.title = payload.title
    quiz.num_questions = payload.num_questions
    quiz.difficulty = payload.difficulty
    quiz.question_styles = payload.question_styles
    quiz.passing_score = payload.passing_score
    quiz.focus_instruction = payload.focus_instruction
    db.commit()
    db.refresh(quiz)
    return quiz


@router.post("/{quiz_id}/documents", response_model=DocumentOut)
async def upload_document(quiz_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    settings = get_legacy_settings()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds the {settings.MAX_UPLOAD_MB}MB upload limit")

    text = extract_text(file.filename, content)
    storage = get_storage()
    storage_path = storage.save(file.filename, content)

    document = Document(
        quiz_id=quiz_id, filename=file.filename, content_type=file.content_type or "",
        size_bytes=len(content), storage_path=storage_path, extracted_text=text, char_count=len(text),
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


@router.get("/{quiz_id}/documents", response_model=list[DocumentOut])
def list_documents(quiz_id: str, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return db.query(Document).filter(Document.quiz_id == quiz_id).order_by(Document.created_at).all()


@router.post("/{quiz_id}/generate", response_model=QuizSummaryOut)
def generate_quiz(quiz_id: str, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    documents = db.query(Document).filter(Document.quiz_id == quiz_id).all()
    if not documents:
        raise HTTPException(status_code=400, detail="Upload at least one document before generating a quiz")

    source_text = "\n\n---\n\n".join(d.extracted_text for d in documents if d.extracted_text)
    if not source_text.strip():
        raise HTTPException(status_code=400, detail="Could not extract any text from the uploaded documents")

    try:
        generate_and_persist_quiz(db, quiz, source_text)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Quiz generation failed: {exc}") from exc

    return _to_summary(db, quiz)


@router.get("/{quiz_id}/questions", response_model=list[QuestionAdminOut])
def list_questions_admin(quiz_id: str, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return db.query(Question).filter(Question.quiz_id == quiz_id).order_by(Question.order_index).all()
