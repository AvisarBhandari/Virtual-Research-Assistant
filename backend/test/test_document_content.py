import pytest

from auth_helpers import auth_header, register_and_login, upload_pdf
from pdf_helpers import make_multi_page_pdf, make_pdf_with_two_images
from app.models.document import Document
from app.models.document_visual import DocumentVisual


@pytest.fixture
def figures_document(client, tmp_path):
    """A user with one processed document that has 2 visuals on page 1."""
    token = register_and_login(client, "owner@example.com")
    pdf_bytes = make_pdf_with_two_images(tmp_path / "figures.pdf").read_bytes()
    response = upload_pdf(client, token, pdf_bytes)
    return token, response.json()["data"]["id"]


def visual_ids(client, token, document_id):
    response = client.get(
        f"/api/v1/documents/{document_id}/visuals", headers=auth_header(token)
    )
    return [item["id"] for item in response.json()["data"]]


def test_upload_response_has_no_file_path(client, tmp_path):
    token = register_and_login(client)
    pdf_bytes = make_multi_page_pdf(tmp_path / "paper.pdf").read_bytes()

    data = upload_pdf(client, token, pdf_bytes).json()["data"]

    assert "file_path" not in data


def test_pages_are_listed_in_order_without_their_text(client, tmp_path):
    token = register_and_login(client)
    pdf_bytes = make_multi_page_pdf(tmp_path / "paper.pdf", pages=3).read_bytes()
    document_id = upload_pdf(client, token, pdf_bytes).json()["data"]["id"]

    response = client.get(f"/api/v1/documents/{document_id}/pages", headers=auth_header(token))

    assert response.status_code == 200
    pages = response.json()["data"]
    assert [p["page_number"] for p in pages] == [1, 2, 3]
    assert "text" not in pages[0]               # the list stays small
    assert pages[0]["extractor"] == "pymupdf"


def test_single_page_includes_its_text(client, tmp_path):
    token = register_and_login(client)
    pdf_bytes = make_multi_page_pdf(tmp_path / "paper.pdf", pages=3).read_bytes()
    document_id = upload_pdf(client, token, pdf_bytes).json()["data"]["id"]

    response = client.get(f"/api/v1/documents/{document_id}/pages/2", headers=auth_header(token))

    assert response.status_code == 200
    assert response.json()["data"]["text"].startswith("Page 2.")


def test_page_that_does_not_exist_gives_404(client, tmp_path):
    token = register_and_login(client)
    pdf_bytes = make_multi_page_pdf(tmp_path / "paper.pdf", pages=3).read_bytes()
    document_id = upload_pdf(client, token, pdf_bytes).json()["data"]["id"]

    response = client.get(f"/api/v1/documents/{document_id}/pages/99", headers=auth_header(token))

    assert response.status_code == 404


def test_document_that_failed_processing_has_no_pages(client):
    token = register_and_login(client)
    document_id = upload_pdf(client, token, b"this is not a pdf").json()["data"]["id"]

    response = client.get(f"/api/v1/documents/{document_id}/pages", headers=auth_header(token))

    assert response.status_code == 200
    assert response.json()["data"] == []


def test_visuals_are_listed_without_server_paths(client, figures_document):
    token, document_id = figures_document

    response = client.get(f"/api/v1/documents/{document_id}/visuals", headers=auth_header(token))

    assert response.status_code == 200
    visuals = response.json()["data"]
    assert sorted(v["kind"] for v in visuals) == ["embedded_image", "page_render"]
    assert all("file_path" not in v for v in visuals)


def test_image_file_can_be_downloaded(client, figures_document):
    token, document_id = figures_document
    visual_id = visual_ids(client, token, document_id)[0]

    response = client.get(
        f"/api/v1/documents/{document_id}/visuals/{visual_id}/file",
        headers=auth_header(token),
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")


def test_other_users_cannot_read_pages_or_images(client, figures_document):
    owner_token, document_id = figures_document
    visual_id = visual_ids(client, owner_token, document_id)[0]
    other_token = register_and_login(client, "other@example.com")

    urls = [
        f"/api/v1/documents/{document_id}/pages",
        f"/api/v1/documents/{document_id}/pages/1",
        f"/api/v1/documents/{document_id}/visuals",
        f"/api/v1/documents/{document_id}/visuals/{visual_id}/file",
    ]
    for url in urls:
        response = client.get(url, headers=auth_header(other_token))
        assert response.status_code == 404, url


def test_no_token_gives_401(client, figures_document):
    _, document_id = figures_document
    assert client.get(f"/api/v1/documents/{document_id}/pages").status_code == 401
    assert client.get(f"/api/v1/documents/{document_id}/visuals").status_code == 401


def test_visual_id_from_another_document_does_not_work(client, tmp_path):
    token = register_and_login(client)
    figures = make_pdf_with_two_images(tmp_path / "figures.pdf").read_bytes()
    plain = make_multi_page_pdf(tmp_path / "plain.pdf").read_bytes()
    first_id = upload_pdf(client, token, figures).json()["data"]["id"]
    second_id = upload_pdf(client, token, plain).json()["data"]["id"]
    visual_id = visual_ids(client, token, first_id)[0]

    # Both documents are mine, but this visual belongs to the first one.
    response = client.get(
        f"/api/v1/documents/{second_id}/visuals/{visual_id}/file",
        headers=auth_header(token),
    )

    assert response.status_code == 404


def test_path_pointing_outside_the_upload_folder_is_refused(
    client, figures_document, db_session, tmp_path
):
    token, document_id = figures_document
    secret = tmp_path.parent / "secret.txt"
    secret.write_text("do not serve me")
    document = db_session.query(Document).one()
    evil = DocumentVisual(
        document_id=document.id, page_number=1, kind="embedded_image",
        file_path="../secret.txt",            # climbs out of the upload folder
        image_format="txt", width=1, height=1,
    )
    db_session.add(evil)
    db_session.commit()

    response = client.get(
        f"/api/v1/documents/{document_id}/visuals/{evil.id}/file",
        headers=auth_header(token),
    )

    assert secret.exists()                    # the file is really there...
    assert response.status_code == 404        # ...but we refuse to serve it