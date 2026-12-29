import os
from io import BytesIO

os.environ["LANGUAGE_TOOL_ENABLED"] = "false"
os.environ["NLI_ENABLED"] = "false"

from fastapi.testclient import TestClient
from docx import Document

from project_reviewer.api import app


client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_serves_home_page_and_assets():
    home = client.get("/")
    assets = client.get("/assets/styles.css")

    assert home.status_code == 200
    assert "ReportCheck" in home.text
    assert assets.status_code == 200
    assert "gradient-text" in assets.text


def test_serves_inline_report_viewer():
    script = client.get("/assets/inline-viewer.js")
    styles = client.get("/assets/inline-viewer.css")

    assert script.status_code == 200
    assert "openInlineViewer" in script.text
    assert styles.status_code == 200
    assert "inline-viewer-layout" in styles.text


def test_rejects_unsupported_file():
    response = client.post(
        "/api/review",
        files={"file": ("report.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400


def test_rejects_invalid_review_mode():
    response = client.post(
        "/api/review?mode=slow",
        files={"file": ("report.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Mode must be either 'fast' or 'deep'."


def test_async_review_job_returns_status():
    document = Document()
    document.add_heading("Abstract", level=1)
    document.add_paragraph("The system achieved 92% accuracy.")
    stream = BytesIO()
    document.save(stream)

    started = client.post(
        "/api/review/async?mode=fast",
        files={
            "file": (
                "report.docx",
                stream.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert started.status_code == 202
    job_id = started.json()["job_id"]
    status = client.get(f"/api/review/job/{job_id}")
    assert status.status_code == 200
    assert status.json()["status"] == "completed"
    assert status.json()["result"]["filename"] == "report.docx"


def test_missing_review_job_returns_not_found():
    response = client.get("/api/review/job/missing")
    assert response.status_code == 404


def test_docx_conversion_requires_libreoffice():
    document = Document()
    document.add_paragraph("Test")
    stream = BytesIO()
    document.save(stream)

    response = client.post(
        "/api/convert/docx",
        files={
            "file": (
                "report.docx",
                stream.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code in {200, 503}


def test_reviews_docx_in_memory():
    document = Document()
    for heading in (
        "Abstract",
        "Introduction",
        "Methodology",
        "Results",
        "Conclusion",
        "References",
    ):
        document.add_heading(heading, level=1)
        document.add_paragraph(f"{heading} content.")

    stream = BytesIO()
    document.save(stream)

    response = client.post(
        "/api/review",
        files={"file": ("report.docx", stream.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["filename"] == "report.docx"
    assert result["file_type"] == "docx"
    assert result["parsed"]["text"].startswith("Abstract")
    assert result["quality_score"] <= 100
    assert result["issue_count"] == len(result["issues"])
    assert "citation_verification" in result
    assert set(result["severity_counts"]) == {"critical", "major", "minor", "low"}
    assert all("page_number" in issue for issue in result["issues"])
    assert result["ai_use_assessment"]["human_review_required"] is True
    assert "abstract_vs_results" in result
    assert "viva_questions" in result
    assert result["quality_breakdown"]["overall"] == result["quality_score"]
    assert all(issue["status"] == "open" for issue in result["issues"])


def test_exports_pdf():
    response = client.post(
        "/api/export/pdf",
        json={
            "filename": "report.docx",
            "quality_score": 100,
            "issue_count": 0,
            "issues": [],
            "fact_verification": [],
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
