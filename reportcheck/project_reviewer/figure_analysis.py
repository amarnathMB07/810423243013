import re
from project_reviewer.models import ParsedDocument, ReviewIssue


def analyze_figures(parsed: ParsedDocument) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    figure_captions = [
        caption
        for caption in parsed.captions
        if caption.lower().startswith(("figure", "fig"))
    ]
    if parsed.figure_count > len(figure_captions):
        issues.append(
            ReviewIssue(
                module="structure",
                category="missing_figure_caption",
                severity="low",
                title="Figure caption may be missing",
                description=(
                    f"Found {parsed.figure_count} figures but "
                    f"{len(figure_captions)} figure captions."
                ),
                suggestion="Add a numbered caption below each figure.",
                evidence=str(parsed.figure_count),
                confidence=0.65,
            )
        )
    chart_words = re.compile(r"\b(chart|graph|plot)\b", re.I)
    if chart_words.search(parsed.text) and parsed.figure_count == 0:
        issues.append(
            ReviewIssue(
                module="structure",
                category="chart_without_figure",
                severity="low",
                title="Chart or graph mentioned without extracted figure",
                description="The text mentions a chart/graph but no figure was extracted.",
                suggestion="Confirm the chart is embedded and readable.",
                evidence="chart/graph",
                confidence=0.55,
            )
        )
    return issues
