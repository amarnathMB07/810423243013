from io import BytesIO

from docx import Document

from project_reviewer.parser import validate_upload


def test_valid_docx_signature_is_accepted():
    document = Document()
    document.add_paragraph("Test")
    stream = BytesIO()
    document.save(stream)

    validate_upload(
        stream.getvalue(),
        "report.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


def test_invalid_pdf_signature_is_rejected():
    try:
        validate_upload(b"not a pdf", "report.pdf", "application/pdf")
    except ValueError:
        return
    raise AssertionError("Expected ValueError")
