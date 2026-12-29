import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections.abc import Callable
from typing import Any

import requests

from project_reviewer.models import ClaimVerdict, ReviewIssue
from project_reviewer.models import ParsedDocument
from project_reviewer.parser import locate_text


CLAIM_PATTERN = re.compile(
    r"\b(?:shows?|proves?|demonstrates?|indicates?|finds?|reports?|states?|"
    r"concludes?|achieved?|resulted?|increased?|decreased?)\b",
    re.IGNORECASE,
)
NEGATION_PATTERN = re.compile(r"\b(?:not|never|no|without|false|incorrect)\b", re.I)
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
CROSSREF_SEARCH_API = "https://api.crossref.org/works"


def extract_claims(text: str) -> list[str]:
    claims = []
    for sentence in re.split(r"[.!?]+", text):
        sentence = sentence.strip()
        if len(sentence.split()) >= 5 and CLAIM_PATTERN.search(sentence):
            claims.append(sentence)
    return claims[:20]


def verify_claims(
    text: str,
    search_fn: Callable[[str], tuple[str, str, str, str] | None] | None = None,
    nli_fn: Callable[[str, str], tuple[str, float]] | None = None,
    parsed: ParsedDocument | None = None,
    search_fns: list[Callable[[str], tuple[str, str, str, str] | None]] | None = None,
) -> list[ClaimVerdict]:
    search_fn = search_fn or wikipedia_search
    search_functions = search_fns or [search_fn]
    verdicts = []
    claims = extract_claims(text)
    if not claims:
        return []

    def verify_one(claim: str) -> ClaimVerdict:
        location = locate_text(parsed, claim) if parsed else (None, "", None, None)
        try:
            evidence_results = [
                evidence
                for function in search_functions
                if (evidence := function(_build_query(claim))) is not None
            ]
        except (requests.RequestException, ValueError, KeyError) as error:
            return ClaimVerdict(
                    claim=claim,
                    label="unverifiable",
                    confidence=0.2,
                    error=f"Evidence retrieval failed: {error}",
                    page_number=location[0],
                    excerpt=location[1],
                    start_offset=location[2],
                    end_offset=location[3],
                )

        if not evidence_results:
            return ClaimVerdict(
                    claim=claim,
                    label="unverifiable",
                    confidence=0.2,
                    error="No authoritative evidence was found.",
                    page_number=location[0],
                    excerpt=location[1],
                    start_offset=location[2],
                    end_offset=location[3],
                )

        evidence = max(
            evidence_results,
            key=lambda item: _overlap_score(claim, item[0]),
        )
        excerpt, url, source, title = evidence
        method = "lexical"
        nli_error = ""
        if nli_fn is not None:
            try:
                label, confidence = nli_fn(claim, excerpt)
                method = "nli"
            except (ImportError, OSError, RuntimeError, ValueError) as error:
                label, confidence = _compare_claim_and_evidence(claim, excerpt)
                method = "lexical_fallback"
                nli_error = f"NLI unavailable: {error}"
        else:
            label, confidence = _compare_claim_and_evidence(claim, excerpt)

        return ClaimVerdict(
                claim=claim,
                label=label,
                confidence=confidence,
                evidence_excerpt=_sentence_excerpt(excerpt),
                evidence_url=url,
                source=f"{source}: {title}",
                method=method,
                nli_error=nli_error,
                source_count=len(evidence_results),
                page_number=location[0],
                excerpt=location[1],
                start_offset=location[2],
                end_offset=location[3],
            )

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(verify_one, claim) for claim in claims]
        verdicts = [future.result() for future in as_completed(futures)]
    return sorted(
        verdicts,
        key=lambda verdict: claims.index(verdict.claim),
    )


def fact_verification_to_issues(verdicts: list[ClaimVerdict]) -> list[ReviewIssue]:
    issues = []
    for verdict in verdicts:
        if verdict.label == "supported":
            continue
        contradicted = verdict.label == "contradicted"
        issues.append(
            ReviewIssue(
                module="fact_verification",
                category=verdict.label,
                severity="high" if contradicted else "medium",
                title="Claim contradicted by evidence"
                if contradicted
                else "Claim requires external verification",
                description=verdict.claim,
                suggestion="Review the claim and attach authoritative evidence before submitting.",
                evidence=verdict.evidence_url or verdict.error,
                source_url=verdict.evidence_url,
                evidence_excerpt=_sentence_excerpt(verdict.evidence_excerpt),
                verdict_label={
                    "supported": "Supported",
                    "contradicted": "Contradicted",
                    "unverifiable": "Not verified",
                }.get(verdict.label, verdict.label),
                evidence_status=(
                    "source_found"
                    if verdict.evidence_url
                    else "no_source_found"
                ),
                confidence=verdict.confidence,
                page_number=verdict.page_number,
                excerpt=verdict.excerpt,
                start_offset=verdict.start_offset,
                end_offset=verdict.end_offset,
            )
        )
    return issues


def wikipedia_search(query: str) -> tuple[str, str, str, str] | None:
    headers = {"User-Agent": "ProjectReportReviewer/1.0"}
    search = requests.get(
        WIKIPEDIA_API,
        params={
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": 1,
            "format": "json",
        },
        headers=headers,
        timeout=8,
    )
    search.raise_for_status()
    search_data: dict[str, Any] = search.json()
    results = search_data.get("query", {}).get("search", [])
    if not results:
        return None

    title = results[0]["title"]
    extract_response = requests.get(
        WIKIPEDIA_API,
        params={
            "action": "query",
            "prop": "extracts",
            "explaintext": 1,
            "exintro": 1,
            "titles": title,
            "format": "json",
        },
        headers=headers,
        timeout=8,
    )
    extract_response.raise_for_status()
    pages = extract_response.json().get("query", {}).get("pages", {})
    extract = next(iter(pages.values()), {}).get("extract", "")
    if not extract:
        return None

    url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
    return extract, url, "Wikipedia", title


def crossref_claim_search(query: str) -> tuple[str, str, str, str] | None:
    response = requests.get(
        CROSSREF_SEARCH_API,
        params={"query": query, "rows": 1},
        headers={"User-Agent": "ProjectReportReviewer/1.0"},
        timeout=8,
    )
    response.raise_for_status()
    items = response.json().get("message", {}).get("items", [])
    if not items:
        return None
    item = items[0]
    title = (item.get("title") or [""])[0]
    abstract = item.get("abstract", "")
    evidence = abstract or title
    if not evidence:
        return None
    doi = item.get("DOI", "")
    url = f"https://doi.org/{doi}" if doi else item.get("URL", "")
    return evidence, url, "Crossref", title


def _build_query(claim: str) -> str:
    terms = re.findall(r"[A-Za-z][A-Za-z0-9-]{3,}", claim)
    return " ".join(dict.fromkeys(terms))[:160]


def _compare_claim_and_evidence(claim: str, evidence: str) -> tuple[str, float]:
    claim_terms = _meaningful_terms(claim)
    evidence_terms = _meaningful_terms(evidence)
    overlap = len(claim_terms & evidence_terms) / max(1, len(claim_terms))
    claim_negated = bool(NEGATION_PATTERN.search(claim))
    evidence_negated = bool(NEGATION_PATTERN.search(evidence))

    if overlap >= 0.25 and claim_negated != evidence_negated:
        return "contradicted", min(0.9, 0.55 + overlap * 0.35)
    if overlap >= 0.25:
        return "supported", min(0.9, 0.55 + overlap * 0.35)
    return "unverifiable", 0.25


def decompose_claim(claim: str) -> list[str]:
    parts = re.split(r"\b(?:and|but|because|while|whereas)\b", claim, flags=re.I)
    return [part.strip() for part in parts if len(part.split()) >= 3]


def _meaningful_terms(text: str) -> set[str]:
    stop_words = {
        "that",
        "this",
        "with",
        "from",
        "have",
        "were",
        "been",
        "shows",
        "show",
        "result",
        "results",
    }
    return {
        word.lower()
        for word in re.findall(r"[A-Za-z]{4,}", text)
        if word.lower() not in stop_words
    }


def _sentence_excerpt(text: str, max_chars: int = 500) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    selected = []
    length = 0
    for sentence in sentences:
        if selected and length + len(sentence) + 1 > max_chars:
            break
        selected.append(sentence)
        length += len(sentence) + 1
    result = " ".join(selected).strip()
    if len(result) <= max_chars:
        return result
    return result[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;") + "..."


def _overlap_score(claim: str, evidence: str) -> float:
    claim_terms = _meaningful_terms(claim)
    evidence_terms = _meaningful_terms(evidence)
    return len(claim_terms & evidence_terms) / max(1, len(claim_terms))
