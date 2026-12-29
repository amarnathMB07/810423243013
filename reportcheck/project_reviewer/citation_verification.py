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
SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}"


def verify_citations(
    parsed: ParsedDocument,
    lookup_fn: Callable[[str], dict[str, Any] | None] | None = None,
    online: bool = True,
    lookup_fns: list[Callable[[str], dict[str, Any] | None]] | None = None,
) -> list[CitationVerdict]:
    lookup_fn = lookup_fn or crossref_lookup
    lookup_functions = lookup_fns or [lookup_fn]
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
            metadata_results = [
                metadata
                for function in lookup_functions
                if (metadata := function(doi)) is not None
            ]
        except (requests.RequestException, ValueError, KeyError) as error:
            return _verdict(
                    parsed,
                    doi=doi,
                    reference=reference,
                    status="unavailable",
                    confidence=0.2,
                    error=f"Crossref lookup failed: {error}",
                )

        if not metadata_results:
            return _verdict(
                    parsed,
                    doi=doi,
                    reference=reference,
                    status="unresolved",
                    confidence=0.9,
                    error="Crossref did not return a matching work.",
                )

        metadata = _merge_metadata(metadata_results)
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
                source_count=len(metadata_results),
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


def semantic_scholar_lookup(doi: str) -> dict[str, Any] | None:
    response = requests.get(
        SEMANTIC_SCHOLAR_URL.format(doi=doi),
        params={"fields": "title,authors,year,venue"},
        headers={"User-Agent": "ProjectReportReviewer/1.0"},
        timeout=10,
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()
    message = response.json()
    return {
        "title": message.get("title", ""),
        "authors": [
            author.get("name", "").split()[-1]
            for author in message.get("authors", [])
            if author.get("name")
        ],
        "year": str(message.get("year", "")),
        "journal": message.get("venue", ""),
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


def citation_reference_mapping(parsed: ParsedDocument) -> dict[str, object]:
    citation_ids = set(re.findall(r"\[(\d+)\]", parsed.text))
    references_match = re.search(r"(?is)\breferences?\b(.*)", parsed.text)
    reference_ids = set(
        re.findall(r"\[(\d+)\]", references_match.group(1))
        if references_match
        else []
    )
    return {
        "cited_ids": sorted(citation_ids, key=int),
        "reference_ids": sorted(reference_ids, key=int),
        "missing_references": sorted(citation_ids - reference_ids, key=int),
        "unused_references": sorted(reference_ids - citation_ids, key=int),
    }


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
    source_count: int = 0,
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
        source_count=source_count,
    )


def _merge_metadata(metadata_results: list[dict[str, Any]]) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for key in ("title", "authors", "year", "journal"):
        values = [metadata.get(key) for metadata in metadata_results if metadata.get(key)]
        if not values:
            continue
        if key == "authors":
            merged[key] = list(dict.fromkeys(author for value in values for author in value))
        else:
            merged[key] = values[0]
    return merged
