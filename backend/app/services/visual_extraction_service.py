import re

from pathlib import Path

import pymupdf

from app.core.config import settings

upload_dir = settings.UPLOAD_DIR
CAPTION = re.compile(
    r"^\s*(fig\.|figure)\s*\d+\s*[.:|]", re.IGNORECASE | re.MULTILINE
)


MIN_IMAGE_AREA_RATIO = 0.05   # ignore images under 5% of the page

def get_visuals_dir(document_id) -> Path:
    """The folder that holds every extracted image of one document."""
    return Path(upload_dir) / "extracted_visuals" / str(document_id)

def get_significant_images(pdf_page) -> list[dict]:
    page_area = pdf_page.rect.width * pdf_page.rect.height
    significant = []
    for info in pdf_page.get_image_info(xrefs=True):
        area = pymupdf.Rect(info["bbox"]).get_area()
        if info["xref"] and area / page_area >= MIN_IMAGE_AREA_RATIO:
            significant.append(info)
    return significant

# Renders whole pages (useful for vector figures that have no embedded image).
def render_pages(
    pdf_path: str,
    document_id: str,
    pages: list[dict],
    dpi: int = 200,
):
    rendered_pages = []

    output_dir = get_visuals_dir(document_id)
    output_dir.mkdir(parents=True, exist_ok=True)

    with pymupdf.open(pdf_path) as doc:
        for page in pages:
            if not page["has_images"] and not CAPTION.search(page["text"]):
                continue

            page_number = page["page_number"]

            path = output_dir / f"page_{page_number}_render.png"

            pix = doc[page_number - 1].get_pixmap(dpi=dpi, alpha=False)
            pix.save(str(path))  # format is taken from the .png extension

            metadata = {
                "page_number": page_number,
                "image_path": str(path),
                "image_format": "PNG",
                "relative_path": path.relative_to(upload_dir).as_posix(),  
                "width": pix.width,
                "height": pix.height,
            }

            rendered_pages.append(metadata)

    return rendered_pages


# Extracts the embedded images from the PDF and saves them as separate files.
def extract_images(
    pdf_path: str,
    document_id: str,
    pages: list[dict]
):
    extracted_images = []
    output_dir = get_visuals_dir(document_id)
    output_dir.mkdir(parents=True, exist_ok=True)

    with pymupdf.open(pdf_path) as doc:
        for page in pages:
            if not page["has_images"]:
                continue

            page_number = page["page_number"]
            pdf_page = doc[page_number - 1]

            # Each entry: (xref, smask, width, height, bpc, colorspace,
            #              alt_colorspace, name, filter, referencer)
            for image_index, img in enumerate(
                get_significant_images(pdf_page), start=1
            ):
                xref = img["xref"]
                original_name = f"xref_{xref}"

                try:
                    info = doc.extract_image(xref)
                    if not info:
                        continue
                    image_data = info["image"]
                    image_format = info["ext"].lower()
                except Exception as e:
                    print(f"Error extracting image from page {page_number}: {e}")
                    continue

                image_path = output_dir / f"page_{page_number}_image_{image_index}.{image_format}"

                with open(image_path, "wb") as img_file:
                    img_file.write(image_data)

                metadata = {
                    "page_number": page_number,
                    "original_image_name": original_name,
                    "image_index": image_index,
                    "image_path": str(image_path),
                    "image_format": image_format,
                    "relative_path": image_path.relative_to(upload_dir).as_posix(), 
                    "width": info["width"],
                    "height": info["height"],
                }

                extracted_images.append(metadata)

    return extracted_images

def resolve_visual_path(relative_path: str) -> Path | None:
    """Turn a stored relative path into a real file path.

    Returns None if the path would escape the upload folder or the file does not exist.
    """
    root = Path(upload_dir).resolve()
    full_path = (root / relative_path).resolve()
    if not full_path.is_relative_to(root) or not full_path.is_file():
        return None
    return full_path
