from project_reviewer.pdf_export import create_review_pdf


def test_pdf_export_returns_pdf_bytes():
    pdf = create_review_pdf(
        {
            "filename": "report.docx",
            "quality_score": 90,
            "issue_count": 1,
            "issues": [
                {
                    "severity": "low",
                    "title": "Test issue",
                    "description": "Test description",
                    "suggestion": "Test suggestion",
                }
            ],
            "fact_verification": [],
        }
    )

    assert pdf.startswith(b"%PDF")
