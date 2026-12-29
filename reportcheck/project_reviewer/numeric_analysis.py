import re
from project_reviewer.models import ParsedDocument, ReviewIssue


def analyze_numeric_units(parsed: ParsedDocument) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    text = parsed.text
    patterns = {
        "percentage": re.compile(r"(?<![\w])(\d+(?:\.\d+)?)\s*%"),
        "decimal": re.compile(r"(?<![\w])0?\.(\d+)"),
        "unit": re.compile(r"(?<![\w])(\d+(?:\.\d+)?)\s*(ms|seconds?|minutes?|hours?|kg|grams?|cm|mm|mb|gb)\b", re.I),
    }
    percentages = [float(value) for value in patterns["percentage"].findall(text)]
    decimals = [float("0." + value) for value in patterns["decimal"].findall(text)]
    units = patterns["unit"].findall(text)
    for percentage in percentages:
        if percentage <= 1:
            issues.append(
                ReviewIssue(
                    module="numeric",
                    category="percentage_scale",
                    severity="medium",
                    title="Percentage scale may be inconsistent",
                    description=f"Percentage value {percentage}% is unusually small.",
                    suggestion="Confirm whether the value should be a decimal or percentage.",
                    evidence=str(percentage),
                    confidence=0.55,
                )
            )
    if percentages and decimals:
        for percentage in percentages:
            for decimal in decimals:
                if abs(percentage / 100 - decimal) <= 0.01:
                    issues.append(
                        ReviewIssue(
                            module="numeric",
                            category="percentage_decimal_equivalent",
                            severity="low",
                            title="Percentage and decimal equivalent found",
                            description=f"{percentage}% and {decimal} may represent the same value.",
                            suggestion="Use one consistent representation.",
                            evidence=f"{percentage}% / {decimal}",
                            confidence=0.6,
                        )
                    )
                    break
    unit_names = [unit[1].lower() for unit in units]
    if "ms" in unit_names and "seconds" in unit_names:
        issues.append(
            ReviewIssue(
                module="numeric",
                category="unit_mismatch",
                severity="medium",
                title="Mixed time units found",
                description="The report uses milliseconds and seconds together.",
                suggestion="Convert values to one time unit or state the conversion.",
                evidence="ms / seconds",
                confidence=0.75,
            )
        )
    return issues
