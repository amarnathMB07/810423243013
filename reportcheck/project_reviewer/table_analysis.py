import re
from project_reviewer.models import ParsedDocument, ReviewIssue


def analyze_tables(parsed: ParsedDocument) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    for table_index, table in enumerate(parsed.tables, start=1):
        if not table:
            continue
        numeric_rows = []
        for row in table:
            values = []
            for cell in row:
                match = re.search(r"-?\d+(?:,\d{3})*(?:\.\d+)?", cell)
                if match:
                    values.append(float(match.group(0).replace(",", "")))
            if values:
                numeric_rows.append(values)
        if len(numeric_rows) < 2:
            continue
        for row_index, values in enumerate(numeric_rows, start=1):
            if len(values) < 2:
                continue
            total = values[-1]
            parts = values[:-1]
            if abs(sum(parts) - total) > max(0.01, abs(total) * 0.02):
                issues.append(
                    ReviewIssue(
                        module="numeric",
                        category="table_total_mismatch",
                        severity="medium",
                        title=f"Table {table_index} total may not match components",
                        description=(
                            f"Row {row_index} components sum to {sum(parts):.2f}, "
                            f"but the final value is {total:.2f}."
                        ),
                        suggestion="Recalculate the table total and confirm units.",
                        evidence="; ".join(str(value) for value in values),
                        confidence=0.7,
                    )
                )
    return issues
