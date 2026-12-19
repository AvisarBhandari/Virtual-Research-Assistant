import pymupdf
import pytesseract
from PIL import Image


class OCRService:

    @staticmethod
    def extract_page(
        pdf_path: str,
        page_number: int,
        dpi: int = 300
    ) -> str:
        """
        Render one PDF page to an image with PyMuPDF
        and extract text using Tesseract OCR.

        page_number is 1-based.
        """
        try:
            with pymupdf.open(pdf_path) as doc:
                page = doc[page_number - 1]
                pix = page.get_pixmap(dpi=dpi, alpha=False)
                image = Image.frombytes(
                    "RGB",
                    (pix.width, pix.height),
                    pix.samples
                )

            text = pytesseract.image_to_string(image)

            return text.strip()
        except Exception as e:
            print(f"Error extracting text from page {page_number}: {e}")
            return ""