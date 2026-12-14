from pathlib import Path
from pdf2image import convert_from_path
from pypdf import PdfReader

@staticmethod
def render_pages(
    pdf_path: str,
    document_id: str,
    pages: list[dict]
):
    rendered_pages = []

    output_dir = Path(
        f"backend/app/uploads/extracted_visuals/{document_id}"
    )

    for page in pages:
        if not page["has_images"]:
            continue

        page_number = page["page_number"]

        path = output_dir / f"page_{page_number}_render.png"
        path.parent.mkdir(parents=True, exist_ok=True)

        image = convert_from_path(
            pdf_path,
            first_page=page_number,
            last_page=page_number
        )[0]

        image.save(path, format="PNG")

        metadata = {
            "page_number": page_number,
            "image_path": str(path),
            "image_format": "PNG",
            "width": image.width,
            "height": image.height,
        }

        rendered_pages.append(metadata)

    return rendered_pages

@staticmethod
def extract_images(
    pdf_path: str,
    document_id: str,
    pages: list[dict]
):
    reader = PdfReader(pdf_path)
    extracted_images = []
    for page in pages:
        if not page["has_images"]:
            continue

        page_number = page["page_number"]
        pdf_page = reader.pages[page_number - 1]

        for image_index, image in enumerate(pdf_page.images):
            image_data = image.data
            image_format = image.format.lower()

            output_dir = Path(
                f"backend/app/uploads/extracted_visuals/{document_id}"
            )
            output_dir.mkdir(parents=True, exist_ok=True)

            image_path = output_dir / f"page_{page_number}_image_{image_index}.{image_format}"

            with open(image_path, "wb") as img_file:
                img_file.write(image_data)

            metadata = {
                "page_number": page_number,
                "image_index": image_index,
                "image_path": str(image_path),
                "image_format": image_format,
                "width": image.width,
                "height": image.height,
            }

            extracted_images.append(metadata)