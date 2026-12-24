import pytest

from pdf_helpers import make_pdf_with_two_images, make_text_pdf
from app.models.document import DocumentStatus
from app.models.document_page import DocumentPage
from app.models.document_visual import DocumentVisual
from app.models.user import User
from app.repositories.document_content_repository import DocumentContentRepository
from app.repositories.document_repository import DocumentRepository
from app.services.document_processing_service import DocumentProcessingService
from app.services.pdf_service import PDFService


@pytest.fixture
def user(db_session):
    user = User(email="t@example.com", username="tester", hashed_password="x")
    db_session.add(user)
    db_session.commit()
    return user


def make_document(db_session, user, path, file_type="application/pdf"):
    return DocumentRepository.create_document(
        db=db_session, user_id=user.id, filename=path.name,
        original_filename=path.name, file_path=str(path),
        file_type=file_type, file_size=1,
    )


def pages_of(db_session, document):
    return db_session.query(DocumentPage).filter_by(document_id=document.id).all()


def test_success_saves_pages_and_marks_ready(db_session, user, tmp_path):
    document = make_document(db_session, user, make_text_pdf(tmp_path / "paper.pdf"))

    DocumentProcessingService.process_document(db_session, document.id)

    db_session.refresh(document)
    pages = pages_of(db_session, document)
    assert document.status == DocumentStatus.READY
    assert document.page_count == 1
    assert document.error_message is None
    assert len(pages) == 1
    assert "Research papers" in pages[0].text


def test_corrupted_file_marks_failed(db_session, user, tmp_path):
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"this is not a pdf")
    document = make_document(db_session, user, bad)

    DocumentProcessingService.process_document(db_session, document.id)

    db_session.refresh(document)
    assert document.status == DocumentStatus.FAILED
    assert document.error_message
    assert pages_of(db_session, document) == []


def test_processing_twice_does_not_duplicate_pages(db_session, user, tmp_path):
    document = make_document(db_session, user, make_text_pdf(tmp_path / "paper.pdf"))

    DocumentProcessingService.process_document(db_session, document.id)
    DocumentProcessingService.process_document(db_session, document.id)

    assert len(pages_of(db_session, document)) == 1


def test_visuals_are_saved_with_relative_paths(db_session, user, tmp_path):
    pdf = make_pdf_with_two_images(tmp_path / "figures.pdf")
    document = make_document(db_session, user, pdf)

    DocumentProcessingService.process_document(db_session, document.id)

    visuals = db_session.query(DocumentVisual).filter_by(document_id=document.id).all()
    assert sorted(v.kind for v in visuals) == ["embedded_image", "page_render"]
    for visual in visuals:
        assert not visual.file_path.startswith("/")
        assert (tmp_path / visual.file_path).exists()


def test_nul_characters_are_removed_before_saving(db_session, user, tmp_path, monkeypatch):
    document = make_document(db_session, user, make_text_pdf(tmp_path / "paper.pdf"))
    real_process = PDFService.process

    def process_with_nul(pdf_path, document_id):
        result = real_process(pdf_path, document_id)
        result["pages"][0]["text"] = "skewness \x00 1.78"
        return result

    monkeypatch.setattr(PDFService, "process", staticmethod(process_with_nul))

    DocumentProcessingService.process_document(db_session, document.id)

    assert pages_of(db_session, document)[0].text == "skewness  1.78"


def test_non_pdf_is_marked_failed_with_message(db_session, user, tmp_path):
    txt = tmp_path / "notes.txt"
    txt.write_text("hello")
    document = make_document(db_session, user, txt, file_type="text/plain")

    DocumentProcessingService.process_document(db_session, document.id)

    db_session.refresh(document)
    assert document.status == DocumentStatus.FAILED
    assert "not supported" in document.error_message


def test_failure_while_saving_rolls_back_pages(db_session, user, tmp_path, monkeypatch):
    document = make_document(db_session, user, make_text_pdf(tmp_path / "paper.pdf"))

    def save_then_crash(db, document_id, pages, visuals):
        db.add_all(pages)
        db.flush()  # written, but not committed
        raise RuntimeError("database exploded")

    monkeypatch.setattr(
        DocumentContentRepository, "replace_content", staticmethod(save_then_crash)
    )

    DocumentProcessingService.process_document(db_session, document.id)

    db_session.refresh(document)
    assert document.status == DocumentStatus.FAILED
    assert "database exploded" in document.error_message
    assert pages_of(db_session, document) == []   # nothing half-saved