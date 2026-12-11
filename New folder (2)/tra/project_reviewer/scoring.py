from project_reviewer.models import ReviewIssue


PENALTIES = {
    "critical": 20,
    "high": 12,
    "medium": 6,
    "low": 2,
}

SEVERITY_LABELS = {
    "critical": "critical",
    "high": "major",
    "medium": "minor",
    "low": "minor",
}


def calculate_quality_score(issues: list[ReviewIssue]) -> int:
    penalty = sum(PENALTIES.get(issue.severity, 0) for issue in issues)
    return max(0, 100 - penalty)


def severity_counts(issues: list[ReviewIssue]) -> dict[str, int]:
    counts = {"critical": 0, "major": 0, "minor": 0}
    for issue in issues:
        label = SEVERITY_LABELS.get(issue.severity, "minor")
        counts[label] += 1
    return counts
