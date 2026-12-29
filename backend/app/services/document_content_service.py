import uuid
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.document_page import DocumentPage
from app.models.document_visual import DocumentVisual
from app.repositories.document_content_repository import DocumentContentRepository
from app.services.document_service import DocumentService
from app.services.visual_extraction_service import resolve_visual_path


class DocumentContentService:
    """Read access to the pages and images extracted from a document.

    Every method first checks that the document belongs to the user: pages contain the private text of the paper.
    """

    @staticmethod
    def get_pages(db: Session, document_id: uuid.UUID, user_id: uuid.UUID) -> list[DocumentPage]:
        DocumentService.get_document_by_id(db, document_id, user_id)  # 404 if not yours
        return DocumentContentRepository.get_pages(db, document_id)

    @staticmethod
    def get_page(db: Session, document_id: uuid.UUID, page_number: int, user_id: uuid.UUID) -> DocumentPage:
        DocumentService.get_document_by_id(db, document_id, user_id)
        page = DocumentContentRepository.get_page(db, document_id, page_number)
        if page is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found")
        return page

    @staticmethod
    def get_visuals(db: Session, document_id: uuid.UUID, user_id: uuid.UUID) -> list[DocumentVisual]:
        DocumentService.get_document_by_id(db, document_id, user_id)
        return DocumentContentRepository.get_visuals(db, document_id)

    @staticmethod
    def get_visual_file(db: Session, document_id: uuid.UUID, visual_id: uuid.UUID, user_id: uuid.UUID) -> Path:
        DocumentService.get_document_by_id(db, document_id, user_id)
        visual = DocumentContentRepository.get_visual(db, document_id, visual_id)
        path = resolve_visual_path(visual.file_path) if visual else None
        if path is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
        return path