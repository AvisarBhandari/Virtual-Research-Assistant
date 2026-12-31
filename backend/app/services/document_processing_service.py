import uuid
import shutil

from sqlalchemy.orm import Session

from app.models.document import DocumentStatus
from app.models.document_page import DocumentPage
from app.models.document_visual import DocumentVisual
from app.repositories.document_content_repository import DocumentContentRepository
from app.repositories.document_repository import DocumentRepository
from app.services.pdf_service import PDFService
from app.services.visual_extraction_service import get_visuals_dir
from app.services.document_indexing_service import DocumentIndexingService
from app.repositories.document_chunk_repository import DocumentChunkRepository

PDF_MIME_TYPE = "application/pdf"


def _clean_text(text: str) -> str:
    # PostgreSQL refuses text that contains NUL (0x00) characters.
    return text.replace("\x00", "")


class DocumentProcessingService:
    @staticmethod
    def process_document(db: Session, document_id: uuid.UUID) -> None:
        document = DocumentRepository.get_document_by_id_any_user(db, document_id)
        if document is None:
            return  # the document was deleted before the job started

        if document.file_type != PDF_MIME_TYPE:
            DocumentRepository.set_status(
                db, document, DocumentStatus.FAILED,
                error_message="Processing for this file type is not supported yet.",
            )
            return

        DocumentRepository.set_status(db, document, DocumentStatus.PROCESSING)

        try:
            result = PDFService.process(document.file_path, str(document.id))

            pages = [
                DocumentPage(
                    document_id=document.id,
                    page_number=page["page_number"],
                    text=_clean_text(page["text"]),
                    extractor=page["extractor"],
                    quality_score=page["quality_score"],
                    garbage_score=page["garbage_score"],
                    decision=page["decision"],
                    decision_reason=page["reason"][:255],
                    character_count=page["character_count"],
                    word_count=page["word_count"],
                    has_images=page["has_images"],
                    candidate_scores=page["candidate_scores"],
                )
                for page in result["pages"]
            ]
            # Chunk the cleaned page text and embed it (can take a while on CPU).
            chunks = DocumentIndexingService.build_chunks(
                document.id, [(page.page_number, page.text) for page in pages]
            )

            DocumentContentRepository.replace_content(db, document.id, pages, visuals)
            DocumentChunkRepository.replace_chunks(db, document.id, chunks)
            DocumentRepository.set_status(
                db, document, DocumentStatus.READY, page_count=result["page_count"]
            )
            visuals = [
                DocumentVisual(
                    document_id=document.id,
                    page_number=item["page_number"],
                    kind=kind,
                    file_path=item["relative_path"],
                    image_format=item["image_format"],
                    width=item["width"],
                    height=item["height"],
                )
                for kind, items in (
                    ("embedded_image", result["images"]),
                    ("page_render", result["rendered_pages"]),
                )
                for item in items
            ]

            DocumentContentRepository.replace_content(db, document.id, pages, visuals)
            DocumentRepository.set_status(
                db, document, DocumentStatus.READY, page_count=result["page_count"]
            )
        except Exception as exc:
            db.rollback()  # throw away any half-saved pages
            document = DocumentRepository.get_document_by_id_any_user(db, document_id)
            if document is None:
                # The user deleted the document while we were working.
                # Nobody needs the result, so remove the images we wrote.
                shutil.rmtree(get_visuals_dir(document_id), ignore_errors=True)
                return
            DocumentRepository.set_status(
                db, document, DocumentStatus.FAILED, error_message=str(exc)[:1000]
            )