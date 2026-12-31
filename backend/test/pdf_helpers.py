import io
import shutil

import pymupdf
import pytest
from PIL import Image

from app.services import visual_extraction_service
from app.services.pdf_service import PDFService

PARAGRAPH = (
    "Research papers describe a problem, the method used to study it, "
    "the data that was collected and the results that were found. "
)

needs_tesseract = pytest.mark.skipif(
    shutil.which("tesseract") is None,
    reason="Tesseract OCR is not installed",
)


def make_text_pdf(path, text=PARAGRAPH * 12):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 790), text, fontsize=11)
    doc.save(str(path))
    return path

def make_multi_page_pdf(path, pages=3):
    """A PDF whose pages start with 'Page 1.', 'Page 2.', ..."""
    doc = pymupdf.open()
    for number in range(1, pages + 1):
        page = doc.new_page()
        page.insert_textbox(
            pymupdf.Rect(50, 50, 545, 790),
            f"Page {number}. " + PARAGRAPH * 10,
            fontsize=11,
        )
    doc.save(str(path))
    return path
def make_blank_pdf(path):
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(path))
    return path


def make_scanned_pdf(path, source_pdf):
    """Turn a text PDF into an image-only PDF (what a scanner produces)."""
    with pymupdf.open(str(source_pdf)) as src:
        pix = src[0].get_pixmap(dpi=150)
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(page.rect, pixmap=pix)
    doc.save(str(path))
    return path


def make_pdf_with_two_images(path):
    """One big figure (about 40% of the page) and one tiny logo."""
    img = Image.new("RGB", (200, 200), "red")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    png = buffer.getvalue()

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(pymupdf.Rect(50, 100, 500, 500), stream=png)  # big
    page.insert_image(pymupdf.Rect(10, 10, 30, 30), stream=png)     # tiny
    page.insert_text((50, 600), "Fig. 1. A red square used as a test figure.")
    doc.save(str(path))
    return path


@pytest.fixture(autouse=True)
def isolate_output_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(visual_extraction_service, "upload_dir", str(tmp_path))


def test_digital_pdf_uses_text_layer(tmp_path):
    pdf = make_text_pdf(tmp_path / "digital.pdf")
    result = PDFService.process(str(pdf), "doc-digital")
    page = result["pages"][0]
    assert result["page_count"] == 1
    assert page["extractor"] == "pymupdf"
    assert page["decision"] == "accept"
    assert "Research papers" in page["text"]


def test_blank_pdf_is_flagged_for_review(tmp_path):
    pdf = make_blank_pdf(tmp_path / "blank.pdf")
    page = PDFService.process(str(pdf), "doc-blank")["pages"][0]
    assert page["character_count"] == 0
    assert page["decision"] == "review"


@needs_tesseract
def test_scanned_pdf_falls_back_to_ocr(tmp_path):
    source = make_text_pdf(tmp_path / "source.pdf")
    scanned = make_scanned_pdf(tmp_path / "scanned.pdf", source)
    page = PDFService.process(str(scanned), "doc-scanned")["pages"][0]
    assert page["extractor"] == "ocr"
    assert "Research" in page["text"]


def test_tiny_images_are_ignored_but_figures_are_kept(tmp_path):
    pdf = make_pdf_with_two_images(tmp_path / "figures.pdf")
    result = PDFService.process(str(pdf), "doc-figures")
    assert len(result["images"]) == 1
    assert result["images"][0]["width"] == 200
    assert len(result["rendered_pages"]) == 1

def make_pdf_with_references(path):
    """One page: a few body sentences, then a References section."""
    body = "1. Introduction\n" + PARAGRAPH * 3
    refs = (
        "\nReferences\n"
        "[1] A. Author, B. Writer, A long enough title of a cited paper, Journal of Tests, 2020.\n"
        "[2] C. Person, Another cited paper with a long title, Journal of Examples, 2021."
    )
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 790), body + refs, fontsize=11)
    doc.save(str(path))
    return path

