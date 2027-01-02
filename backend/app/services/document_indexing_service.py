import logging
import uuid

from app.models.document_chunk import DocumentChunk
from app.services import embedding_service
from app.services.chunking_service import chunk_pages, is_boilerplate_section, search_text

logger = logging.getLogger(__name__)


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
        texts = [search_text(chunk.section, chunk.text) for chunk in text_chunks]
        DocumentIndexingService._warn_about_long_chunks(embedder, document_id, texts)
        vectors = embedder.embed_documents(texts)

        return [
            DocumentChunk(
                document_id=document_id,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                section=chunk.section[:255],
                text=chunk.text,
                word_count=chunk.word_count,
                is_boilerplate=is_boilerplate_section(chunk.section),
                embedding_model=embedder.model_name,
                embedding=vector,
            )
            for chunk, vector in zip(text_chunks, vectors)
        ]

    @staticmethod
    def _warn_about_long_chunks(embedder, document_id: uuid.UUID, texts: list[str]) -> None:
        """A model silently ignores everything after its token limit."""
        if not hasattr(embedder, "count_tokens"):
            return
        limit = embedder.max_tokens
        for index, tokens in enumerate(embedder.count_tokens(texts)):
            if tokens > limit:
                logger.warning(
                    "Chunk %s of document %s has %s tokens; the model reads only %s",
                    index, document_id, tokens, limit,
                )