import uuid

from sqlalchemy.orm import Session

from app.models.document_chunk import DocumentChunk


class DocumentChunkRepository:
    @staticmethod
    def replace_chunks(
        db: Session, document_id: uuid.UUID, chunks: list[DocumentChunk]
    ) -> None:
        """Delete the old chunks of a document and add the new ones.

        Does NOT commit: the caller commits once, together with the pages
        and the document status.
        """
        db.query(DocumentChunk).filter(DocumentChunk.document_id == document_id).delete()
        db.add_all(chunks)