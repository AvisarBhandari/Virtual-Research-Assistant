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


