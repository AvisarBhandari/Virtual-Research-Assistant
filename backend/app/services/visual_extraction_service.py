from pathlib import Path
from pdf2image import convert_from_path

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