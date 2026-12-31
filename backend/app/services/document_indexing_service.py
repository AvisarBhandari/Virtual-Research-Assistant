import uuid

from app.models.document_chunk import DocumentChunk
from app.services import embedding_service
from app.services.chunking_service import chunk_pages, is_reference_section


class DocumentIndexingService:
    @staticmethod
    def build_chunks(
        document_id: uuid.UUID, pages: list[tuple[int, str]]
    ) -> list[DocumentChunk]:
        """pages: [(page_number, text), ...] -> chunk rows that carry their vectors.

        Nothing is saved here; the caller adds the rows to its transaction.
        """
        text_chunks = chunk_pages(pages)
        if not text_chunks:
            return []

        embedder = embedding_service.get_embedder()
        vectors = embedder.embed_documents([chunk.text for chunk in text_chunks])

        return [
            DocumentChunk(
                document_id=document_id,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                section=chunk.section[:255],
                text=chunk.text,
                word_count=chunk.word_count,
                is_reference=is_reference_section(chunk.section),
                embedding_model=embedder.model_name,
                embedding=vector,
            )
            for chunk, vector in zip(text_chunks, vectors)
        ]