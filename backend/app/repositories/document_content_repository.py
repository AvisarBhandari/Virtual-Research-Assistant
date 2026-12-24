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