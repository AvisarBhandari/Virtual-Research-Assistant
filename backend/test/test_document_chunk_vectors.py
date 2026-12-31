import pymupdf
import pytest
from sqlalchemy.exc import DataError

from app.core.config import settings
from app.models.document_chunk import DocumentChunk
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.services.document_processing_service import DocumentProcessingService
from app.services.embedding_service import get_embedder

DIM = settings.EMBEDDING_DIMENSION

"""Needs a real PostgreSQL with pgvector (set TEST_DATABASE_URL), otherwise skipped."""

def unit_vector(position):
    vector = [0.0] * DIM
    vector[position] = 1.0
    return vector


def make_document(pg_session, path="x.pdf"):
    user = User(email="v@example.com", username="vector", hashed_password="x")
    pg_session.add(user)
    pg_session.commit()
    return DocumentRepository.create_document(
        db=pg_session, user_id=user.id, filename="x.pdf", original_filename="x.pdf",
        file_path=str(path), file_type="application/pdf", file_size=1,
    )


def make_chunk(document, index, text, embedding):
    return DocumentChunk(
        document_id=document.id, chunk_index=index, page_number=1, section="Test",
        text=text, word_count=len(text.split()), embedding_model="test",
        embedding=embedding,
    )


def test_nearest_chunk_comes_first(pg_session):
    document = make_document(pg_session)
    pg_session.add_all([
        make_chunk(document, 0, "cats", unit_vector(0)),
        make_chunk(document, 1, "dogs", unit_vector(1)),
        make_chunk(document, 2, "finance", unit_vector(2)),
    ])
    pg_session.commit()
    question = unit_vector(0)
    question[1] = 0.1          # mostly 'cats', a little 'dogs'

    nearest = (
        pg_session.query(DocumentChunk.text)
        .order_by(DocumentChunk.embedding.cosine_distance(question))
        .limit(2)
        .all()
    )

    assert [row[0] for row in nearest] == ["cats", "dogs"]


def test_a_vector_of_the_wrong_size_is_rejected_by_the_database(pg_session):
    document = make_document(pg_session)
    pg_session.add(make_chunk(document, 0, "bad", [0.1, 0.2, 0.3]))

    with pytest.raises(DataError):
        pg_session.commit()


def test_a_processed_pdf_can_be_searched_by_meaning_of_its_words(pg_session, tmp_path):
    pages = [
        "Crude oil prices surged after the supply cuts, and energy markets reacted "
        "strongly to the oil shock. Refineries raised the price of fuel for transport.",
        "Coffee growers in Brazil faced a severe drought, and arabica coffee prices "
        "climbed as the harvest shrank. Roasters passed the higher coffee cost on to cafes.",
        "The wavelet transform decomposes a signal into time and frequency components. "
        "Wavelet coherence then measures the local correlation between two signals.",
    ]
    pdf_path = tmp_path / "topics.pdf"
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_textbox(pymupdf.Rect(50, 50, 545, 790), text, fontsize=11)
    doc.save(str(pdf_path))
    document = make_document(pg_session, pdf_path)

    DocumentProcessingService.process_document(pg_session, document.id)

    question = get_embedder().embed_query("what happened to coffee prices in Brazil")
    best = (
        pg_session.query(DocumentChunk)
        .order_by(DocumentChunk.embedding.cosine_distance(question))
        .first()
    )
    assert best.page_number == 2