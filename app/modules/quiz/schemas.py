from typing import Optional

from pydantic import BaseModel, Field

# Only "multiple_choice" is implemented today. The field stays a list so the request
# shape doesn't need to change when more types (true_false, short_answer, ...) are added
# later - callers can already pass ["multiple_choice"] explicitly and future values will
# just start being accepted.
SUPPORTED_QUESTION_TYPES = ["multiple_choice"]
PLANNED_QUESTION_TYPES = ["true_false", "short_answer", "fill_in_blank"]


class QuestionTypeInfo(BaseModel):
    id: str
    label: str
    available: bool


class QuestionTypesResponse(BaseModel):
    question_types: list[QuestionTypeInfo]


class OptionOut(BaseModel):
    id: str
    label: str


class GeneratedQuestion(BaseModel):
    id: str
    type: str
    prompt: str
    options: list[OptionOut]
    correct_option_ids: list[str]
    explanation: str
    category: str
    difficulty: str
    source_document: Optional[str] = None


class GenerateQuizResponse(BaseModel):
    questions: list[GeneratedQuestion]
    documents_used: list[str]
    warnings: list[str] = Field(default_factory=list)
