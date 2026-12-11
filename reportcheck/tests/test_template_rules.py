from project_reviewer.models import ParsedDocument
from project_reviewer.template_rules import check_template


def test_academic_template_reports_missing_sections():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text="Abstract\nIntroduction\nMethodology",
        page_count=40,
    )

    issues = check_template(parsed, "academic")

    assert any(issue.category == "template_missing_section" for issue in issues)
    assert "references" in next(
        issue.description for issue in issues
        if issue.category == "template_missing_section"
    )


def test_template_reports_page_limit():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text="abstract introduction methodology results conclusion",
        page_count=3,
    )

    issues = check_template(parsed, "general")

    assert any(issue.category == "template_page_limit" for issue in issues)
