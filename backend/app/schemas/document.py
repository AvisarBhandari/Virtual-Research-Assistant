import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    filename: str
    original_filename: str
    file_path: str
    file_type: str
    file_size: int
    status: str
    page_count: int | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentUploadResponse(BaseModel):
    status: str = "success"
    message: str
    data: DocumentResponse



class DocumentListResponse(BaseModel):
    status: str = "success"
    message: str
    data: list[DocumentResponse]

class DocumentPageSummary(BaseModel):
    page_number: int
    extractor: str
    quality_score: float
    decision: str
    decision_reason: str
    character_count: int
    word_count: int
    has_images: bool

    model_config = ConfigDict(from_attributes=True)


class DocumentPageDetail(DocumentPageSummary):
    text: str


class DocumentVisualResponse(BaseModel):
    id: uuid.UUID
    page_number: int
    kind: str
    image_format: str
    width: int
    height: int
    caption: str | None = None
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PageListResponse(BaseModel):
    status: str = "success"
    message: str
    data: list[DocumentPageSummary]


class PageDetailResponse(BaseModel):
    status: str = "success"
    message: str
    data: DocumentPageDetail


class VisualListResponse(BaseModel):
    status: str = "success"
    message: str
    data: list[DocumentVisualResponse]

