import uuid
import os
import shutil

from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.repositories.document_repository import DocumentRepository
from app.models.document import Document
from app.services.visual_extraction_service import get_visuals_dir 

ALLOWED_FILE_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


class DocumentService:
    @staticmethod
    def validate_file(
        file_type: str,
        file_size: int,
    ) -> None:

        # Validate file type
        if file_type not in ALLOWED_FILE_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported file type"
            )

        # Validate file size
        if file_size <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="File cannot be empty"
            )

        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File size exceeds the 10 MB limit",
            )

    @staticmethod
    def create_document(
        db: Session,
        user_id: uuid.UUID,
        filename: str,
        original_filename: str,
        file_path: str,
        file_type: str,
        file_size: int,
    ):
        DocumentService.validate_file(
            file_type=file_type,
            file_size=file_size,
        )

        document = DocumentRepository.create_document(
            db=db,
            user_id=user_id,
            filename=filename,
            original_filename=original_filename,
            file_path=file_path,
            file_type=file_type,
            file_size=file_size,
        )

        return document

    @staticmethod
    def get_user_documents(
        db: Session,
        user_id: uuid.UUID
    ) -> list[Document]:
        documents = DocumentRepository.get_documents_by_user(
            db=db,
            user_id=user_id
        )

        return documents

    @staticmethod
    def get_document_by_id(
        db: Session,
        document_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> Document:
        document = DocumentRepository.get_document_by_id(
            db=db,
            document_id=document_id,
            user_id=user_id
        )
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        return document
    @staticmethod
    def delete_document(
        db: Session,
        document_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> Document:

        # First first the document and verify ownership
        document = DocumentRepository.get_document_by_id(
            db=db,
            document_id=document_id,
            user_id=user_id
        )

        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        # Remember where the files are BEFORE the database row disappears
        file_path = document.file_path
        visuals_dir = get_visuals_dir(document.id)

        # Delete the database record
        delete_document = DocumentRepository.delete_document(
            db=db,
            document_id=document_id,
            user_id=user_id
        )


        # Files last: if this fails we only leave harmless orphan files,
        # never a record that points at missing files.
        Path(file_path).unlink(missing_ok=True)
        shutil.rmtree(visuals_dir, ignore_errors=True)

        return delete_document