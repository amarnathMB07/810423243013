from project_reviewer.models import ReviewIssue
from project_reviewer.scoring import severity_counts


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
        "minor": 2,
    }
