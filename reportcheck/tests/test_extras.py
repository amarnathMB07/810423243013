from project_reviewer.extras import check_abstract_vs_results, generate_viva_questions
from project_reviewer.models import ParsedDocument


def test_abstract_vs_results_detects_missing_number():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text=(
            "Abstract\nThe system achieved 92% accuracy.\n"
            "Introduction\nThis project reviews reports.\n"
            "Results\nThe system achieved 88% accuracy.\n"
            "Conclusion\nThe project is complete."
        ),
    )

    comparison = check_abstract_vs_results(parsed)

    assert comparison["status"] == "review_required"
    assert "92" in comparison["missing_from_results"]


def test_viva_questions_are_generated():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text="Methodology\nThe system uses Python.\nResults\nThe results are valid.",
    )

    questions = generate_viva_questions(parsed)

    assert len(questions) >= 5
    assert any("methodology" in question.lower() for question in questions)
