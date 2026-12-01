from typing import Dict, List

from pydantic import BaseModel


class ModelProfileInfo(BaseModel):
    model: str
    display_name: str


class ModelsResponse(BaseModel):
    allowed_profiles: List[str]
    profiles: Dict[str, ModelProfileInfo]
    note: str


class GenerateMeta(BaseModel):
    type: str
    profile: str
    model_used: str
    width: int
    height: int
    size_bytes: int
    thumb_width: int
    thumb_height: int
    thumb_size_bytes: int
    elapsed_ms: int


class IntegrationNotes(BaseModel):
    render_image: str
    render_thumbnail: str
    recommended_profile: str


class GenerateSuccessResponse(BaseModel):
    success: bool
    request_id: str
    message: str
    image_base64: str
    thumbnail_base64: str
    meta: GenerateMeta
    warnings: List[str]
    integration_notes: IntegrationNotes


class ErrorDetail(BaseModel):
    success: bool = False
    request_id: str = ""
    message: str
    error: str
    hint: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail
