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
    "low": "low",
}


WEIGHTS = {
    "structure": 25,
    "language": 20,
    "numeric": 15,
    "citation": 20,
    "fact_verification": 20,
}


def calculate_quality_score(issues: list[ReviewIssue]) -> int:
    return calculate_quality_breakdown(issues)["overall"]


def calculate_quality_breakdown(issues: list[ReviewIssue]) -> dict[str, object]:
    breakdown: dict[str, int] = {}
    deductions: dict[str, list[dict[str, object]]] = {}
    for module, weight in WEIGHTS.items():
        module_issues = [issue for issue in issues if issue.module == module]
        if module == "fact_verification":
            module_issues = [
                issue for issue in module_issues
                if issue.category == "contradicted"
            ]
        penalty = sum(PENALTIES.get(issue.severity, 0) for issue in module_issues)
        breakdown[module] = max(0, weight - min(weight, penalty))
        deductions[module] = [
            {
                "title": issue.title,
                "severity": issue.severity,
                "penalty": PENALTIES.get(issue.severity, 0),
            }
            for issue in module_issues
        ]

    overall = round(sum(breakdown.values()) / sum(WEIGHTS.values()) * 100)
    return {
        "overall": max(0, min(100, overall)),
        "dimensions": breakdown,
        "deductions": deductions,
        "weights": WEIGHTS,
        "grade": _grade(overall),
        "confidence": "high" if len(issues) >= 2 else "medium",
    }


def _grade(score: int) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 60:
        return "Needs improvement"
    return "Requires major revision"


def severity_counts(issues: list[ReviewIssue]) -> dict[str, int]:
    counts = {"critical": 0, "major": 0, "minor": 0, "low": 0}
    for issue in issues:
        label = SEVERITY_LABELS.get(issue.severity, "minor")
        counts[label] += 1
    return counts
