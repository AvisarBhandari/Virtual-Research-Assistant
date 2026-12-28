import os
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services.document_service import DocumentService
from app.services.document_jobs import enqueue_processing
from app.schemas.document import (DocumentResponse, DocumentUploadResponse, DocumentListResponse)


router = APIRouter()

UPLOAD_DIR = settings.UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload", status_code=status.HTTP_201_CREATED,response_model=DocumentUploadResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    
):
    file_size = file.size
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
    # TODO : Remove 'file_path' when the backend is ready.(for testing purposes Only).
    document = DocumentService.create_document(
        db= db,
        user_id= current_user.id,
        filename= unique_filename,
        original_filename= file.filename,
        file_path= file_path,
        file_type= file.content_type,
        file_size= file_size,
    )
    enqueue_processing(background_tasks, document.id)
    return {
        "status": "success",
        "message": "Document uploaded successfully. Processing started.",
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