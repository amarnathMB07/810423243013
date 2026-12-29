import re
from collections import Counter

from project_reviewer.models import ParsedDocument, ReviewIssue
from project_reviewer.language import check_with_language_tool
from project_reviewer.parser import locate_text
from project_reviewer.template_rules import check_template


REQUIRED_SECTIONS = (
    "abstract",
    "introduction",
    "methodology",
    "results",
    "conclusion",
    "references",
)

NUMBER_PATTERN = re.compile(r"(?<![\w.])-?\d+(?:,\d{3})*(?:\.\d+)?(?:%|[A-Za-z]+)?")
CITATION_PATTERN = re.compile(r"\[(\d+)\]")
CLAIM_PATTERN = re.compile(
    r"\b(?:shows?|proves?|demonstrates?|indicates?|finds?|reports?|states?|concludes?)\b",
    re.IGNORECASE,
)


def run_core_checks(
    parsed: ParsedDocument,
    use_language_tool: bool = False,
    template_profile: str = "general",
) -> list[ReviewIssue]:
    issues = [
        *check_structure(parsed),
        *check_language(parsed, use_language_tool=use_language_tool),
        *check_numeric_consistency(parsed),
        *check_citations(parsed),
        *check_template(parsed, template_profile),
    ]
    return sorted(issues, key=lambda issue: _severity_rank(issue.severity))


def check_structure(parsed: ParsedDocument) -> list[ReviewIssue]:
    normalized = parsed.text.lower()
    missing = [
        section
        for section in REQUIRED_SECTIONS
        if not re.search(rf"(?m)^\s*{re.escape(section)}(?:\s*[:.-]|\s*$)", normalized)
    ]
    if not missing:
        return []

    return [
        ReviewIssue(
            module="structure",
            category="missing_section",
            severity="high" if len(missing) >= 3 else "medium",
            title="Required section missing",
            description=f"Could not find: {', '.join(missing)}.",
            suggestion="Add the missing section with a clear heading and relevant content.",
            evidence=", ".join(missing),
            confidence=0.85,
        )
    ]


def check_language(
    parsed: ParsedDocument,
    use_language_tool: bool = False,
) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    repeated_word = re.compile(r"\b([A-Za-z]{2,})\s+\1\b", re.IGNORECASE)
    repeated_matches = list(repeated_word.finditer(parsed.text))
    repeated = [match.group(0) for match in repeated_matches]
    if repeated:
        common = Counter(
            match.group(1).lower() for match in repeated_matches
        ).most_common(3)
        evidence = repeated[0]
        location = locate_text(parsed, evidence)
        issues.append(
            ReviewIssue(
                module="language",
                category="repeated_word",
                severity="low",
                title="Repeated words found",
                description=f"Detected repeated words such as: {', '.join(word for word, _ in common)}.",
                suggestion="Review the highlighted repeated words and remove accidental duplication.",
                evidence=evidence,
                confidence=0.9,
                page_number=location[0],
                excerpt=location[1],
                start_offset=location[2],
                end_offset=location[3],
            )
        )

    long_sentences = [
        sentence
        for sentence in re.split(r"[.!?]+", parsed.text)
        if len(sentence.split()) > 45
    ]
    if long_sentences:
        evidence = long_sentences[0]
        location = locate_text(parsed, evidence)
        issues.append(
            ReviewIssue(
                module="language",
                category="long_sentence",
                severity="low",
                title="Long sentences found",
                description=f"Found {len(long_sentences)} sentences with more than 45 words.",
                suggestion="Split long sentences to improve readability.",
                evidence=evidence[:240],
                confidence=0.75,
                page_number=location[0],
                excerpt=location[1],
                start_offset=location[2],
                end_offset=location[3],
            )
        )

    if use_language_tool:
        tool_matches, tool_error = check_with_language_tool(parsed.text)
        if tool_error:
            issues.append(
                ReviewIssue(
                    module="language",
                    category="language_tool_unavailable",
                    severity="low",
                    title="LanguageTool check unavailable",
                    description=tool_error,
                    suggestion="Run the check again after LanguageTool is available.",
                    confidence=0.0,
                )
            )
        for match in tool_matches:
            offset = int(match["offset"])
            length = int(match["length"])
            evidence = parsed.text[offset : offset + length] or match["message"]
            location = locate_text(parsed, evidence)
            replacements = ", ".join(match["replacements"]) or "none"
            issues.append(
                ReviewIssue(
                    module="language",
                    category=str(match["category"]),
                    severity="medium",
                    title=str(match["rule_id"]),
                    description=str(match["message"]),
                    suggestion=f"Suggested replacement(s): {replacements}.",
                    evidence=evidence,
                    confidence=0.9,
                    page_number=location[0],
                    excerpt=location[1],
                    start_offset=location[2],
                    end_offset=location[3],
                )
            )
    return issues


def check_numeric_consistency(parsed: ParsedDocument) -> list[ReviewIssue]:
    abstract_match = re.search(
        r"(?is)\babstract\b\s*(?:[:.-]\s*)?(.*?)(?=\n\s*(?:introduction|chapter|1\s*[.)]))",
        parsed.text,
    )
    if not abstract_match:
        return []

    abstract = abstract_match.group(1)
    remaining = parsed.text.replace(abstract, "", 1)
    abstract_numbers = set(NUMBER_PATTERN.findall(abstract))
    remaining_numbers = set(NUMBER_PATTERN.findall(remaining))
    missing = sorted(abstract_numbers - remaining_numbers)
    if not missing:
        return []

    location = locate_text(parsed, missing[0])
    return [
        ReviewIssue(
            module="numeric",
            category="abstract_number_not_repeated",
            severity="medium",
            title="Abstract number not found elsewhere",
            description=f"Numbers from the abstract were not found elsewhere: {', '.join(missing)}.",
            suggestion="Confirm the values and add the supporting table or result if they are valid.",
            evidence=", ".join(missing),
            confidence=0.7,
            page_number=location[0],
            excerpt=location[1],
            start_offset=location[2],
            end_offset=location[3],
        )
    ]


def check_citations(parsed: ParsedDocument) -> list[ReviewIssue]:
    citation_ids = set(CITATION_PATTERN.findall(parsed.text))
    references_match = re.search(r"(?is)\breferences?\b(.*)", parsed.text)
    reference_ids = (
        set(CITATION_PATTERN.findall(references_match.group(1))) if references_match else set()
    )
    missing = sorted(citation_ids - reference_ids, key=int)
    if not missing:
        return []

    location = locate_text(parsed, f"[{missing[0]}]")
    return [
        ReviewIssue(
            module="citation",
            category="missing_reference",
            severity="high",
            title="Citation has no matching reference",
            description=f"Citation numbers have no matching reference: {', '.join(missing)}.",
            suggestion="Add the missing reference or correct the citation number.",
            evidence=", ".join(missing),
            confidence=0.95,
            page_number=location[0],
            excerpt=location[1],
            start_offset=location[2],
            end_offset=location[3],
        )
    ]


def _severity_rank(severity: str) -> int:
    return {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(severity, 4)
