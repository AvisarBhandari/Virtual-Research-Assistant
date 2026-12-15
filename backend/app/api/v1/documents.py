from email import message
import os
import uuid

from annotated_types import DocInfo
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, routing, status
from sqlalchemy.orm import Session


from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.services.document_service import MAX_FILE_SIZE
from app.models.user import User
from app.services.document_service import DocumentService
from app.schemas.document import (DocumentResponse, DocumentUploadResponse, DocumentListResponse)
from app.repositories.document_repository import DocumentRepository

router = APIRouter()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
MAX_BYTES = MAX_FILE_SIZE * 1024 * 1024  # Convert MB to bytes

@router.post("/upload", status_code=status.HTTP_201_CREATED,response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    
):
    
    # 1. Fast and easy check via Countent-Length header
    countent_length = file.headers.get("Content-Length")
    if countent_length is not None and int(countent_length) > MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds the maximum limit of {MAX_FILE_SIZE} MB."
        )
    # 2 & 3 Get exact size without loading the whole file into RAM
    # 2. Check file.size directly (0 bytes loaded in RAM, pointer stays at 0)
    file_size = file.size
    # 3. Fallback if file.size is None (e.g., chunked transfer encoding)
    if file_size is None:
        file_size = 0
        chunk_size = 1024 * 1024  # 1 MB
        while chunk := await file.read(chunk_size):
            file_size += len(chunk)
            if file_size > MAX_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File size exceeds the maximum limit of {MAX_FILE_SIZE} MB."
                )

    # Validate the uploaded file
    DocumentService.validate_file(
        file_type=file.content_type,
        file_size=file_size,
    )
    file_cuntent = await file.read()
    # Generate unique filename
    file_extension = os.path.splitext(file.filename)[1]

    unique_filename = f"{uuid.uuid4()}{file_extension}"
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    file_path = os.path.join(
        UPLOAD_DIR,
        unique_filename
    )

    # Save the file 
    with open(file_path, "wb") as buffer:
        buffer.write(file_cuntent)

    # Create database record
    # TODO : Remove 'file_path' when the model is ready to be used in the response. For now, we return the document object directly.
    document = DocumentService.create_document(
        db= db,
        user_id= current_user.id,
        filename= unique_filename,
        original_filename= file.filename,
        file_path= file_path,
        file_type= file.content_type,
        file_size= file_size,
    )
    return {
        "status": "success",
        "message": "Document uploaded successfull",
        "data": document,
    }    


@router.get("", response_model=DocumentListResponse)
async def get_user_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    documents = DocumentService.get_user_documents(
        db = db,
        user_id = current_user.id
    )
    return {
        "status": "success",
        "message": "Documents retrieved successfully",
        "data": documents,
    }


@router.get(
    "/{document_id}",
    response_model=DocumentResponse
)
async def get_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> DocumentResponse:
    document = DocumentService.get_document_by_id(
        db=db,
        document_id=document_id,
        user_id=current_user.id
    )
    return document


@router.delete(
    "/{document_id}"

)
async def delete_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    DocumentService.delete_document(
        db=db,
        document_id=document_id,
        user_id=current_user.id
    )
    return {
        "status": "success",
        "message": "Document deleted successfully"
    }