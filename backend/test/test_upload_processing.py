import pytest
from fastapi.testclient import TestClient

from auth_helpers import register_and_login
from pdf_helpers import make_text_pdf
from app.api.v1 import documents as documents_module
from app.main import app
from app.models.document import DocumentStatus
from app.models.document_page import DocumentPage
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.services import document_jobs


@pytest.fixture
def client(db_session, tmp_path, monkeypatch):
    # Save uploads in a throwaway folder, not the real uploads directory.
    monkeypatch.setattr(documents_module, "UPLOAD_DIR", str(tmp_path / "uploads"))
    # The background job opens its own session; give it the test database.
    monkeypatch.setattr(document_jobs, "session_local", lambda: db_session)
    return TestClient(app)


def upload(client, token, content, filename="paper.pdf"):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, "application/pdf")},
        headers={"Authorization": f"Bearer {token}"},
    )


def test_upload_starts_processing_and_document_becomes_ready(client, db_session, tmp_path):
    token = register_and_login(client)
    pdf_bytes = make_text_pdf(tmp_path / "source.pdf").read_bytes()

    response = upload(client, token, pdf_bytes)

    assert response.status_code == 201
    document_id = response.json()["data"]["id"]
    # TestClient finishes background tasks before returning, so we can look now.
    body = client.get(
        f"/api/v1/documents/{document_id}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert body["status"] == "ready"
    assert body["page_count"] == 1
    assert body["error_message"] is None
    assert db_session.query(DocumentPage).count() == 1


def test_upload_of_a_broken_pdf_ends_up_failed_with_a_reason(client):
    token = register_and_login(client)

    response = upload(client, token, b"this is not a pdf")

    assert response.status_code == 201   # the upload itself succeeded
    document_id = response.json()["data"]["id"]
    body = client.get(
        f"/api/v1/documents/{document_id}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert body["status"] == "failed"
    assert body["error_message"]


def test_upload_requires_login(client):
    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("paper.pdf", b"x", "application/pdf")},
    )
    assert response.status_code == 401


def make_doc(db_session, user):
    return DocumentRepository.create_document(
        db=db_session, user_id=user.id, filename="f.pdf",
        original_filename="f.pdf", file_path="x",
        file_type="application/pdf", file_size=1,
    )


def test_restart_marks_stuck_documents_failed(db_session):
    user = User(email="s@example.com", username="stuck", hashed_password="x")
    db_session.add(user)
    db_session.commit()
    stuck = make_doc(db_session, user)
    done = make_doc(db_session, user)
    stuck.status = DocumentStatus.PROCESSING
    done.status = DocumentStatus.READY
    db_session.commit()

    changed = DocumentRepository.fail_stuck_documents(db_session)

    db_session.refresh(stuck)
    db_session.refresh(done)
    assert changed == 1
    assert stuck.status == DocumentStatus.FAILED
    assert "restart" in stuck.error_message
    assert done.status == DocumentStatus.READY