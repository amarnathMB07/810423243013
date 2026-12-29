from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ParsedDocument:
    filename: str
    file_type: str
    text: str
    tables: list[list[list[str]]] = field(default_factory=list)
    captions: list[str] = field(default_factory=list)
    pages: list[str] = field(default_factory=list)
    page_count: int = 1
    figure_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReviewIssue:
    module: str
    category: str
    severity: str
    title: str
    description: str
    suggestion: str
    evidence: str = ""
    confidence: float = 1.0
    page_number: int | None = None
    excerpt: str = ""
    start_offset: int | None = None
    end_offset: int | None = None
    status: str = "open"
    source_url: str = ""
    evidence_excerpt: str = ""
    verdict_label: str = ""
    evidence_status: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ClaimVerdict:
    claim: str
    label: str
    confidence: float
    evidence_excerpt: str = ""
    evidence_url: str = ""
    source: str = ""
    error: str = ""
    method: str = "lexical"
    nli_error: str = ""
    source_count: int = 0
    page_number: int | None = None
    excerpt: str = ""
    start_offset: int | None = None
    end_offset: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CitationVerdict:
    doi: str
    reference: str
    status: str
    confidence: float
    source_url: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str = ""
    page_number: int | None = None
    excerpt: str = ""
    source_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuthorshipAssessment:
    score: int
    assessment: str
    confidence: str
    human_review_required: bool
    indicators: list[str] = field(default_factory=list)
    method: str = "calibrated_heuristic"
    section_scores: dict[str, int] = field(default_factory=dict)
    probability: float = 0.0
    provider_error: str = ""
    disclaimer: str = (
        "This is a heuristic estimate, not proof of AI authorship. "
        "Human review is required."
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReviewResult:
    filename: str
    file_type: str
    quality_score: int
    issue_count: int
    issues: list[ReviewIssue]
    parsed: ParsedDocument
    notes: list[str] = field(default_factory=list)
    fact_verification: list[ClaimVerdict] = field(default_factory=list)
    citation_verification: list[CitationVerdict] = field(default_factory=list)
    ai_use_assessment: AuthorshipAssessment | None = None
    abstract_vs_results: dict[str, Any] = field(default_factory=dict)
    viva_questions: list[str] = field(default_factory=list)
    viva_answers: list[dict[str, str]] = field(default_factory=list)
    severity_counts: dict[str, int] = field(default_factory=dict)
    quality_breakdown: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
