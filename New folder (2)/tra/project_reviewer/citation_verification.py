import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections.abc import Callable
from typing import Any

import requests

from project_reviewer.models import CitationVerdict, ParsedDocument, ReviewIssue
from project_reviewer.parser import locate_text


DOI_PATTERN = re.compile(
    r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+",
    re.IGNORECASE,
)
DOI_PREFIX_PATTERN = re.compile(r"\bdoi\s*[:=]\s*(\S+)", re.IGNORECASE)
CROSSREF_URL = "https://api.crossref.org/works/{doi}"


def verify_citations(
    parsed: ParsedDocument,
    lookup_fn: Callable[[str], dict[str, Any] | None] | None = None,
    online: bool = True,
) -> list[CitationVerdict]:
    lookup_fn = lookup_fn or crossref_lookup
    verdicts: list[CitationVerdict] = []
    references = _reference_lines(parsed.text)

    def verify_one(reference: str) -> CitationVerdict | None:
        doi_match = DOI_PATTERN.search(reference)
        doi = doi_match.group(0).rstrip(".,;") if doi_match else ""
        prefix_match = DOI_PREFIX_PATTERN.search(reference)
        malformed = bool(prefix_match and not doi)

        if malformed:
            return _verdict(
                    parsed,
                    doi=prefix_match.group(1).rstrip(".,;"),
                    reference=reference,
                    status="malformed",
                    confidence=0.95,
                    error="DOI format is malformed.",
                )
        if not doi:
            return None

        if not online:
            return _verdict(
                parsed,
                doi=doi,
                reference=reference,
                status="not_checked",
                confidence=0.0,
                source_url=f"https://doi.org/{doi}",
                error="Deep Crossref verification was not requested.",
            )

        try:
            metadata = lookup_fn(doi)
        except (requests.RequestException, ValueError, KeyError) as error:
            return _verdict(
                    parsed,
                    doi=doi,
                    reference=reference,
                    status="unavailable",
                    confidence=0.2,
                    error=f"Crossref lookup failed: {error}",
                )

        if metadata is None:
            return _verdict(
                    parsed,
                    doi=doi,
                    reference=reference,
                    status="unresolved",
                    confidence=0.9,
                    error="Crossref did not return a matching work.",
                )

        mismatches = _metadata_mismatches(reference, metadata)
        status = "metadata_mismatch" if mismatches else "verified"
        return _verdict(
                parsed,
                doi=doi,
                reference=reference,
                status=status,
                confidence=0.9 if status == "verified" else 0.75,
                source_url=f"https://doi.org/{doi}",
                metadata=metadata,
                error=", ".join(mismatches),
            )

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(verify_one, reference) for reference in references]
        verdicts = []
        for future in as_completed(futures):
            verdict = future.result()
            if verdict is not None:
                verdicts.append(verdict)
    return verdicts


def citation_verification_to_issues(
    verdicts: list[CitationVerdict],
) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    for verdict in verdicts:
        if verdict.status in {"verified", "not_checked"}:
            continue
        title_by_status = {
            "malformed": "Malformed DOI",
            "unresolved": "DOI not found in Crossref",
            "unavailable": "Citation verification unavailable",
            "metadata_mismatch": "Reference metadata does not match Crossref",
        }
        severity = "low" if verdict.status == "unavailable" else "high"
        issues.append(
            ReviewIssue(
                module="citation",
                category=verdict.status,
                severity=severity,
                title=title_by_status[verdict.status],
                description=verdict.error,
                suggestion=(
                    "Correct the DOI and reference metadata, then verify the entry."
                    if verdict.status != "unavailable"
                    else "Retry the check when Crossref is available."
                ),
                evidence=verdict.doi or verdict.reference,
                confidence=verdict.confidence,
                page_number=verdict.page_number,
                excerpt=verdict.excerpt,
            )
        )
    return issues


def crossref_lookup(doi: str) -> dict[str, Any] | None:
    response = requests.get(
        CROSSREF_URL.format(doi=doi),
        headers={"User-Agent": "ProjectReportReviewer/1.0 (mailto:example@example.com)"},
        timeout=10,
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()
    message = response.json().get("message", {})
    return {
        "title": (message.get("title") or [""])[0],
        "authors": [
            author.get("family", "")
            for author in message.get("author", [])
            if author.get("family")
        ],
        "year": _extract_year(message),
        "journal": (message.get("container-title") or [""])[0],
    }


def _reference_lines(text: str) -> list[str]:
    references_match = re.search(r"(?is)\breferences?\b(.*)", text)
    section = references_match.group(1) if references_match else text
    return [
        line.strip()
        for line in section.splitlines()
        if line.strip()
        and (DOI_PATTERN.search(line) or DOI_PREFIX_PATTERN.search(line))
    ]


def _metadata_mismatches(reference: str, metadata: dict[str, Any]) -> list[str]:
    normalized = _normalize(reference)
    mismatches = []

    title = _normalize(metadata.get("title", ""))
    title_terms = set(title.split())
    reference_terms = set(normalized.split())
    overlap = len(title_terms & reference_terms) / max(1, len(title_terms))
    if title and overlap < 0.5:
        mismatches.append("title")

    authors = metadata.get("authors", [])
    if authors and not any(_normalize(author) in normalized for author in authors):
        mismatches.append("author")

    year = str(metadata.get("year", ""))
    if year and year not in normalized:
        mismatches.append("year")

    journal = _normalize(metadata.get("journal", ""))
    if journal and not any(term in normalized for term in journal.split() if len(term) > 3):
        mismatches.append("journal")

    return mismatches


def _extract_year(message: dict[str, Any]) -> str:
    for field in ("published-print", "published-online", "issued", "created"):
        date_parts = message.get(field, {}).get("date-parts", [])
        if date_parts and date_parts[0]:
            return str(date_parts[0][0])
    return ""


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _verdict(
    parsed: ParsedDocument,
    *,
    doi: str,
    reference: str,
    status: str,
    confidence: float,
    source_url: str = "",
    metadata: dict[str, Any] | None = None,
    error: str = "",
) -> CitationVerdict:
    location = locate_text(parsed, reference)
    return CitationVerdict(
        doi=doi,
        reference=reference,
        status=status,
        confidence=confidence,
        source_url=source_url,
        metadata=metadata or {},
        error=error,
        page_number=location[0],
        excerpt=location[1],
    )
