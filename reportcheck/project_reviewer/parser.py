import io
import re
import zipfile
import os
import base64

import fitz
import requests
from docx import Document

from project_reviewer.models import ParsedDocument


SUPPORTED_EXTENSIONS = {".pdf", ".docx"}


def validate_upload(
    file_bytes: bytes,
    filename: str,
    content_type: str = "",
) -> None:
    extension = _extension(filename)
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file type. Upload a PDF or DOCX file.")

    if extension == ".pdf":
        if not file_bytes.startswith(b"%PDF-"):
            raise ValueError("The PDF file signature is invalid.")
        if content_type and content_type not in {
            "application/pdf",
            "application/octet-stream",
        }:
            raise ValueError("The uploaded file MIME type does not match PDF.")
        return

    if not zipfile.is_zipfile(io.BytesIO(file_bytes)):
        raise ValueError("The DOCX file signature is invalid.")
    with zipfile.ZipFile(io.BytesIO(file_bytes)) as archive:
        if "[Content_Types].xml" not in archive.namelist():
            raise ValueError("The DOCX package is incomplete.")
    if content_type and content_type not in {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
    }:
        raise ValueError("The uploaded file MIME type does not match DOCX.")


def parse_document(file_bytes: bytes, filename: str) -> ParsedDocument:
    extension = _extension(filename)
    if extension == ".pdf":
        return _parse_pdf(file_bytes, filename)
    if extension == ".docx":
        return _parse_docx(file_bytes, filename)
    raise ValueError("Unsupported file type. Upload a PDF or DOCX file.")


def _extension(filename: str) -> str:
    return "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _parse_pdf(file_bytes: bytes, filename: str) -> ParsedDocument:
    document = fitz.open(stream=file_bytes, filetype="pdf")
    text_parts: list[str] = []
    tables: list[list[list[str]]] = []
    captions: list[str] = []
    pages: list[str] = []
    figure_count = 0
    page_count = document.page_count

    try:
        for page in document:
            page_text = page.get_text("text").strip()
            if not page_text:
                page_text = _ocr_page(page)
            pages.append(page_text)
            if page_text:
                text_parts.append(page_text)
            captions.extend(_extract_captions(page_text))
            figure_count += len(page.get_images(full=True))

            for table in page.find_tables():
                extracted = table.extract()
                if extracted:
                    tables.append(
                        [[cell if cell is not None else "" for cell in row] for row in extracted]
                    )
    finally:
        document.close()

    return ParsedDocument(
        filename=filename,
        file_type="pdf",
        text="\n\n".join(text_parts),
        tables=tables,
        captions=captions,
        pages=pages,
        page_count=page_count,
        figure_count=figure_count,
    )


def _parse_docx(file_bytes: bytes, filename: str) -> ParsedDocument:
    document = Document(io.BytesIO(file_bytes))
    text_parts: list[str] = []
    captions: list[str] = []

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            text_parts.append(text)
            captions.extend(_extract_captions(text))

    tables = [
        [[cell.text.strip() for cell in row.cells] for row in table.rows]
        for table in document.tables
    ]
    table_text = [
        " ".join(cell.strip() for row in table for cell in row if cell.strip())
        for table in tables
    ]
    text_parts.extend(table_text)

    text = "\n".join(text_parts)
    page_count = max(1, _estimate_page_count(text_parts))
    pages = _split_pages(text, page_count)

    return ParsedDocument(
        filename=filename,
        file_type="docx",
        text=text,
        tables=tables,
        captions=captions,
        pages=pages,
        page_count=page_count,
        figure_count=sum(
            1 for paragraph in document.paragraphs
            if "graphic" in paragraph._p.xml.lower()
        ),
    )


def _extract_captions(text: str) -> list[str]:
    pattern = re.compile(r"(?im)^(?:figure|fig\.?|table)\s+\d+[^\n]*$")
    return [match.group(0).strip() for match in pattern.finditer(text)]


def _estimate_page_count(text_parts: list[str]) -> int:
    characters = sum(len(text) for text in text_parts)
    return max(1, (characters + 2999) // 3000)


def _split_pages(text: str, page_count: int) -> list[str]:
    if page_count <= 1:
        return [text]
    page_size = max(1, (len(text) + page_count - 1) // page_count)
    pages = [
        text[index : index + page_size]
        for index in range(0, len(text), page_size)
    ]
    return pages or [text]


def _ocr_page(page) -> str:
    api_url = os.getenv("OCR_API_URL")
    if not api_url:
        return ""
    api_key = os.getenv("OCR_API_KEY")
    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2))
    image = base64.b64encode(pixmap.tobytes("png")).decode("ascii")
    if "ocr.space" in api_url.lower():
        if not api_key:
            return ""
        response = requests.post(
            api_url,
            data={
                "apikey": api_key,
                "language": "eng",
                "isOverlayRequired": "false",
                "base64Image": f"data:image/png;base64,{image}",
            },
            timeout=30,
        )
    else:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        response = requests.post(
            api_url,
            json={"image": image, "language": "eng"},
            headers=headers,
            timeout=30,
        )
    response.raise_for_status()
    payload = response.json()
    if "ocr.space" in api_url.lower():
        parsed_results = payload.get("ParsedResults") or []
        return "\n".join(
            str(result.get("ParsedText", "")).strip()
            for result in parsed_results
            if result.get("ParsedText")
        )
    return str(payload.get("text", "")).strip()


def locate_text(
    parsed: ParsedDocument,
    text: str,
) -> tuple[int | None, str, int | None, int | None]:
    query = text.strip()
    if not query:
        return None, "", None, None

    for page_number, page in enumerate(parsed.pages or [parsed.text], start=1):
        start = page.find(query)
        if start >= 0:
            end = start + len(query)
            excerpt = page[max(0, start - 40) : min(len(page), end + 80)]
            return page_number, excerpt, start, end

    if len(query) > 40:
        return locate_text(parsed, query[:40])
    return None, query[:160], None, None
