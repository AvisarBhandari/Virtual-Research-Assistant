from pathlib import Path

from auth_helpers import auth_header, register_and_login, upload_pdf
from pdf_helpers import make_pdf_with_two_images
from app.models.document import Document
from app.models.document_page import DocumentPage
from app.models.document_visual import DocumentVisual
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.services import visual_extraction_service
from app.services.document_processing_service import DocumentProcessingService
from app.services.pdf_service import PDFService


def test_delete_removes_record_pdf_and_extracted_images(client, db_session, tmp_path):
    token = register_and_login(client)
    pdf_bytes = make_pdf_with_two_images(tmp_path / "source.pdf").read_bytes()
    document_id = upload_pdf(client, token, pdf_bytes).json()["data"]["id"]

    document = db_session.query(Document).one()
    pdf_on_disk = Path(document.file_path)
    visuals_dir = visual_extraction_service.get_visuals_dir(document_id)
    # Sanity check: the upload and the processing really created these.
    assert pdf_on_disk.exists()
    assert visuals_dir.exists() and any(visuals_dir.iterdir())
    assert db_session.query(DocumentPage).count() == 1
    assert db_session.query(DocumentVisual).count() == 2

    response = client.delete(f"/api/v1/documents/{document_id}", headers=auth_header(token))

    assert response.status_code == 200
    assert not pdf_on_disk.exists()
    assert not visuals_dir.exists()
    assert db_session.query(DocumentPage).count() == 0      # cascade
    assert db_session.query(DocumentVisual).count() == 0    # cascade
    gone = client.get(f"/api/v1/documents/{document_id}", headers=auth_header(token))
    assert gone.status_code == 404


def test_cannot_delete_someone_elses_document(client, db_session, tmp_path):
    owner_token = register_and_login(client, "owner@example.com")
    other_token = register_and_login(client, "other@example.com")
    pdf_bytes = make_pdf_with_two_images(tmp_path / "source.pdf").read_bytes()
    document_id = upload_pdf(client, owner_token, pdf_bytes).json()["data"]["id"]
    pdf_on_disk = Path(db_session.query(Document).one().file_path)

    response = client.delete(f"/api/v1/documents/{document_id}", headers=auth_header(other_token))

    assert response.status_code == 404
    assert pdf_on_disk.exists()                              # files untouched
    assert db_session.query(Document).count() == 1           # record untouched


def test_deleting_a_document_that_was_never_processed_still_works(client, db_session):
    token = register_and_login(client)
    document_id = upload_pdf(client, token, b"this is not a pdf").json()["data"]["id"]

    response = client.delete(f"/api/v1/documents/{document_id}", headers=auth_header(token))

    assert response.status_code == 200   # no visuals folder existed; that's fine


def test_document_deleted_during_processing_leaves_nothing_behind(
    db_session, tmp_path, monkeypatch
):
    user = User(email="r@example.com", username="racer", hashed_password="x")
    db_session.add(user)
    db_session.commit()
    pdf = make_pdf_with_two_images(tmp_path / "paper.pdf")
    document = DocumentRepository.create_document(
        db=db_session, user_id=user.id, filename="paper.pdf",
        original_filename="paper.pdf", file_path=str(pdf),
        file_type="application/pdf", file_size=1,
    )
    document_id, owner_id = document.id, user.id
    real_process = PDFService.process

    def process_then_user_deletes(pdf_path, doc_id):
        result = real_process(pdf_path, doc_id)   # images are written to disk
        DocumentRepository.delete_document(db_session, document_id, owner_id)
        return result                             # ...and then the user clicked delete

    monkeypatch.setattr(PDFService, "process", staticmethod(process_then_user_deletes))

    # Must finish quietly instead of crashing.
    DocumentProcessingService.process_document(db_session, document_id)

    assert not visual_extraction_service.get_visuals_dir(document_id).exists()
    assert db_session.query(DocumentPage).count() == 0