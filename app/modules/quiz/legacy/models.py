import uuid
import datetime as dt

from sqlalchemy import String, Integer, Float, Boolean, ForeignKey, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.modules.quiz.legacy.database import Base


def gen_id() -> str:
    return uuid.uuid4().hex


def utcnow() -> dt.datetime:
    return dt.datetime.utcnow()


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_id)
    title: Mapped[str] = mapped_column(String, default="Untitled Quiz")
    status: Mapped[str] = mapped_column(String, default="draft")  # draft|generating|ready|failed
    num_questions: Mapped[int] = mapped_column(Integer, default=10)
    difficulty: Mapped[str] = mapped_column(String, default="mixed")  # easy|medium|hard|mixed
    question_styles: Mapped[list] = mapped_column(JSON, default=list)
    passing_score: Mapped[int] = mapped_column(Integer, default=80)
    focus_instruction: Mapped[str] = mapped_column(Text, default="")
    error_message: Mapped[str] = mapped_column(Text, default="")
    categories: Mapped[list] = mapped_column(JSON, default=list)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=4)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    documents: Mapped[list["Document"]] = relationship(back_populates="quiz", cascade="all, delete-orphan")
    questions: Mapped[list["Question"]] = relationship(
        back_populates="quiz", cascade="all, delete-orphan", order_by="Question.order_index"
    )
    attempts: Mapped[list["Attempt"]] = relationship(back_populates="quiz", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_id)
    quiz_id: Mapped[str] = mapped_column(String, ForeignKey("quizzes.id"))
    filename: Mapped[str] = mapped_column(String)
    content_type: Mapped[str] = mapped_column(String, default="")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    storage_path: Mapped[str] = mapped_column(String)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    char_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    quiz: Mapped["Quiz"] = relationship(back_populates="documents")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_id)
    quiz_id: Mapped[str] = mapped_column(String, ForeignKey("quizzes.id"))
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    type: Mapped[str] = mapped_column(String)
    prompt: Mapped[str] = mapped_column(Text)
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    options: Mapped[list] = mapped_column(JSON, default=list)
    correct_option_ids: Mapped[list] = mapped_column(JSON, default=list)
    explanation: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String, default="General")
    difficulty: Mapped[str] = mapped_column(String, default="medium")

    quiz: Mapped["Quiz"] = relationship(back_populates="questions")


class Attempt(Base):
    __tablename__ = "attempts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_id)
    quiz_id: Mapped[str] = mapped_column(String, ForeignKey("quizzes.id"))
    status: Mapped[str] = mapped_column(String, default="in_progress")  # in_progress|completed
    current_index: Mapped[int] = mapped_column(Integer, default=0)
    score_percent: Mapped[float] = mapped_column(Float, default=0.0)
    correct_count: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=True)

    quiz: Mapped["Quiz"] = relationship(back_populates="attempts")
    answers: Mapped[list["AnswerRecord"]] = relationship(back_populates="attempt", cascade="all, delete-orphan")


class AnswerRecord(Base):
    __tablename__ = "answer_records"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_id)
    attempt_id: Mapped[str] = mapped_column(String, ForeignKey("attempts.id"))
    question_id: Mapped[str] = mapped_column(String, ForeignKey("questions.id"))
    selected_option_ids: Mapped[list] = mapped_column(JSON, default=list)
    correct: Mapped[bool] = mapped_column(Boolean, default=False)
    answered_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    attempt: Mapped["Attempt"] = relationship(back_populates="answers")
    question: Mapped["Question"] = relationship()
