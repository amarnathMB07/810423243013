from project_reviewer.models import ReviewIssue
from project_reviewer.scoring import calculate_quality_breakdown, severity_counts


def test_severity_counts_use_dashboard_categories():
    issues = [
        ReviewIssue("structure", "x", "critical", "x", "x", "x"),
        ReviewIssue("language", "x", "high", "x", "x", "x"),
        ReviewIssue("numeric", "x", "medium", "x", "x", "x"),
        ReviewIssue("citation", "x", "low", "x", "x", "x"),
    ]

    assert severity_counts(issues) == {
        "critical": 1,
        "major": 1,
        "minor": 1,
        "low": 1,
    }


def test_quality_breakdown_is_weighted_and_explainable():
    issues = [
        ReviewIssue("structure", "x", "high", "x", "x", "x"),
        ReviewIssue("language", "x", "low", "x", "x", "x"),
    ]

    breakdown = calculate_quality_breakdown(issues)

    assert breakdown["overall"] == 86
    assert breakdown["dimensions"]["structure"] == 13
    assert breakdown["dimensions"]["language"] == 18
    assert breakdown["grade"] == "Good"
    assert breakdown["deductions"]["structure"][0]["penalty"] == 12


def test_unverifiable_fact_does_not_deduct_fact_score():
    issues = [
        ReviewIssue(
            "fact_verification",
            "unverifiable",
            "medium",
            "Claim requires external verification",
            "x",
            "x",
        )
    ]

    breakdown = calculate_quality_breakdown(issues)

    assert breakdown["dimensions"]["fact_verification"] == 20
