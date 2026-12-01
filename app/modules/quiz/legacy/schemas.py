import datetime as dt
from typing import Optional, Any

from pydantic import BaseModel, Field, ConfigDict

QUESTION_TYPES = [
    "multiple_choice", "true_false", "scenario", "multi_select",
    "spot_the_risk", "safe_or_risky", "best_response",
]


class QuizCreate(BaseModel):
    title: str = "Untitled Quiz"


class QuizConfigure(BaseModel):
    title: Optional[str] = None
    num_questions: int = Field(default=10, ge=3, le=25)
    difficulty: str = "mixed"
    question_styles: list[str] = Field(default_factory=list)
    passing_score: int = Field(default=80, ge=0, le=100)
    focus_instruction: str = ""


class QuizOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    status: str
    num_questions: int
    difficulty: str
    question_styles: list[str]
    passing_score: int
    focus_instruction: str
    error_message: str
    categories: list[str]
    estimated_minutes: int
    created_at: dt.datetime
    updated_at: dt.datetime


class QuizSummaryOut(QuizOut):
    question_count: int = 0
    document_count: int = 0
    interactive_type_count: int = 0


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    quiz_id: str
    filename: str
    content_type: str
    size_bytes: int
    char_count: int
    created_at: dt.datetime


class QuestionAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    quiz_id: str
    order_index: int
    type: str
    prompt: str
    context: dict
    options: list
    correct_option_ids: list
    explanation: str
    category: str
    difficulty: str


class QuestionPublicOut(BaseModel):
    id: str
    order_index: int
    total_questions: int
    type: str
    prompt: str
    context: dict
    options: list
    category: str
    difficulty: str


class NextQuestionOut(BaseModel):
    completed: bool
    question: Optional[QuestionPublicOut] = None


class AttemptCreate(BaseModel):
    pass


class AttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    quiz_id: str
    status: str
    current_index: int
    score_percent: float
    correct_count: int
    passed: bool
    started_at: dt.datetime
    completed_at: Optional[dt.datetime]


class AnswerSubmit(BaseModel):
    question_id: str
    selected_option_ids: list[str]


class AnswerResult(BaseModel):
    correct: bool
    correct_option_ids: list[str]
    explanation: str
    attempt_complete: bool
    next_index: Optional[int] = None


class CategoryBreakdown(BaseModel):
    category: str
    correct: int
    total: int
    percent: float


class ResultsOut(BaseModel):
    attempt_id: str
    quiz_id: str
    quiz_title: str
    score_percent: float
    correct_count: int
    total_questions: int
    passed: bool
    passing_score: int
    strengths: list[str]
    improvement_areas: list[str]
    category_breakdown: list[CategoryBreakdown]
    review: list[dict[str, Any]]
