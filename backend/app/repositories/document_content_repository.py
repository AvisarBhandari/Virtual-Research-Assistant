import uuid

from sqlalchemy.orm import Session

from app.models.document_page import DocumentPage
from app.models.document_visual import DocumentVisual


class DocumentContentRepository:
    @staticmethod
    def replace_content(db: Session, document_id: uuid.UUID,
                        pages: list[DocumentPage], visuals: list[DocumentVisual]) -> None:
        """Delete old pages/visuals of a document and add the new ones.

        Does NOT commit: the caller commits once, so the content and the document status are saved together (all or nothing).
        """
        db.query(DocumentPage).filter(DocumentPage.document_id == document_id).delete()
        db.query(DocumentVisual).filter(DocumentVisual.document_id == document_id).delete()
        db.add_all(pages)
        db.add_all(visuals)

    @staticmethod
    def get_pages(db: Session, document_id: uuid.UUID) -> list[DocumentPage]:
        return (
            db.query(DocumentPage)
            .filter(DocumentPage.document_id == document_id)
            .order_by(DocumentPage.page_number)
            .all()
        )

    @staticmethod
    def get_page(db: Session, document_id: uuid.UUID, page_number: int) -> DocumentPage | None:
        return (
            db.query(DocumentPage)
            .filter(
                DocumentPage.document_id == document_id,
                DocumentPage.page_number == page_number,
            )
            .first()
        )

    @staticmethod
    def get_visuals(db: Session, document_id: uuid.UUID) -> list[DocumentVisual]:
        return (
            db.query(DocumentVisual)
            .filter(DocumentVisual.document_id == document_id)
            .order_by(DocumentVisual.page_number, DocumentVisual.kind)
            .all()
        )

    @staticmethod
    def get_visual(db: Session, document_id: uuid.UUID, visual_id: uuid.UUID) -> DocumentVisual | None:
        # Filter by BOTH ids: a visual id from another document must not work under this document's URL.
        return (
            db.query(DocumentVisual)
            .filter(
                DocumentVisual.id == visual_id,
                DocumentVisual.document_id == document_id,
            )
            .first()
        )