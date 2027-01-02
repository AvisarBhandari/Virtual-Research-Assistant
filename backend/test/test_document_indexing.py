import pytest
import logging
import uuid

from auth_helpers import auth_header, register_and_login, upload_pdf
from pdf_helpers import make_blank_pdf, make_multi_page_pdf, make_pdf_with_references

from app.core.config import settings
from app.models.document import DocumentStatus
from app.models.document_chunk import DocumentChunk
from app.models.document_page import DocumentPage
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.services import embedding_service
from app.services.document_processing_service import DocumentProcessingService
from app.services.document_indexing_service import DocumentIndexingService


@pytest.fixture
def user(db_session):
    user = User(email="i@example.com", username="indexer", hashed_password="x")
    db_session.add(user)
    db_session.commit()
    return user


def make_document(db_session, user, path):
    return DocumentRepository.create_document(
        db=db_session, user_id=user.id, filename=path.name,
        original_filename=path.name, file_path=str(path),
        file_type="application/pdf", file_size=1,
    )


def chunks_of(db_session, document):
    return (
        db_session.query(DocumentChunk)
        .filter_by(document_id=document.id)
        .order_by(DocumentChunk.chunk_index)
        .all()
    )


def test_processing_saves_chunks_with_page_section_and_vector(db_session, user, tmp_path):
    pdf = make_multi_page_pdf(tmp_path / "paper.pdf", pages=3)
    document = make_document(db_session, user, pdf)

    DocumentProcessingService.process_document(db_session, document.id)

    chunks = chunks_of(db_session, document)
    assert {c.page_number for c in chunks} == {1, 2, 3}
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(len(c.embedding) == settings.EMBEDDING_DIMENSION for c in chunks)
    assert all(c.embedding_model == "hashing-bag-of-words" for c in chunks)
    assert all(c.text and c.section for c in chunks)


def test_processing_twice_does_not_duplicate_chunks(db_session, user, tmp_path):
    document = make_document(db_session, user, make_multi_page_pdf(tmp_path / "paper.pdf"))

    DocumentProcessingService.process_document(db_session, document.id)
    first = len(chunks_of(db_session, document))
    DocumentProcessingService.process_document(db_session, document.id)

    db_session.refresh(document)
    assert document.status == DocumentStatus.READY      # the second run must SUCCEED...
    assert first > 0
    assert len(chunks_of(db_session, document)) == first   # ...and not add duplicates


def test_boilerplate_chunks_are_flagged(db_session, user, tmp_path):
    document = make_document(db_session, user, make_pdf_with_references(tmp_path / "paper.pdf"))

    DocumentProcessingService.process_document(db_session, document.id)

    chunks = chunks_of(db_session, document)
    assert any(c.is_boilerplate for c in chunks)
    assert any(not c.is_boilerplate for c in chunks)
    assert all("References" in c.section for c in chunks if c.is_boilerplate)


def test_a_page_without_text_gives_a_ready_document_with_no_chunks(db_session, user, tmp_path):
    document = make_document(db_session, user, make_blank_pdf(tmp_path / "blank.pdf"))

    DocumentProcessingService.process_document(db_session, document.id)

    db_session.refresh(document)
    assert document.status == DocumentStatus.READY
    assert chunks_of(db_session, document) == []


def test_if_embedding_fails_nothing_is_saved_and_the_reason_is_kept(
    db_session, user, tmp_path, monkeypatch
):
    class BrokenEmbedder:
        model_name = "broken"
        dimension = settings.EMBEDDING_DIMENSION

        def embed_documents(self, texts):
            raise RuntimeError("model download failed")

    monkeypatch.setattr(embedding_service, "get_embedder", lambda: BrokenEmbedder())
    document = make_document(db_session, user, make_multi_page_pdf(tmp_path / "paper.pdf"))

    DocumentProcessingService.process_document(db_session, document.id)

    db_session.refresh(document)
    assert document.status == DocumentStatus.FAILED
    assert "model download failed" in document.error_message
    assert chunks_of(db_session, document) == []
    assert db_session.query(DocumentPage).filter_by(document_id=document.id).count() == 0


def test_deleting_a_document_deletes_its_chunks(client, db_session, tmp_path):
    token = register_and_login(client)
    pdf_bytes = make_multi_page_pdf(tmp_path / "paper.pdf").read_bytes()
    document_id = upload_pdf(client, token, pdf_bytes).json()["data"]["id"]
    assert db_session.query(DocumentChunk).count() > 0

    client.delete(f"/api/v1/documents/{document_id}", headers=auth_header(token))

    assert db_session.query(DocumentChunk).count() == 0

def test_chunks_longer_than_the_model_limit_are_logged(monkeypatch, caplog):
    class TightEmbedder:
        model_name = "tight"
        dimension = settings.EMBEDDING_DIMENSION
        max_tokens = 10

        def count_tokens(self, texts):
            return [len(text.split()) for text in texts]

        def embed_documents(self, texts):
            return [[0.0] * self.dimension for _ in texts]

    monkeypatch.setattr(embedding_service, "get_embedder", lambda: TightEmbedder())
    page_text = "Energy markets react to shocks in many different ways. " * 4

    with caplog.at_level(logging.WARNING):
        DocumentIndexingService.build_chunks(uuid.uuid4(), [(1, page_text)])

    assert "the model reads only 10" in caplog.text
def test_the_section_title_is_part_of_the_text_that_gets_embedded(monkeypatch):
    seen = []

    class RecordingEmbedder:
        model_name = "recording"
        dimension = settings.EMBEDDING_DIMENSION

        def embed_documents(self, texts):
            seen.extend(texts)
            return [[0.0] * self.dimension for _ in texts]

    monkeypatch.setattr(embedding_service, "get_embedder", lambda: RecordingEmbedder())
    page = "3.2.1. Data description\nThe analysis is based on daily closing prices obtained from Yahoo Finance."

    chunks = DocumentIndexingService.build_chunks(uuid.uuid4(), [(1, page)])

    assert seen[0].startswith("3.2.1. Data description. The analysis")
    assert chunks[0].text.startswith("The analysis")        # the stored text stays clean
    