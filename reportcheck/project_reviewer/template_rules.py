from dataclasses import dataclass

from project_reviewer.models import ParsedDocument, ReviewIssue


@dataclass(frozen=True)
class TemplateProfile:
    name: str
    required_sections: tuple[str, ...]
    min_pages: int
    max_pages: int
    require_table_captions: bool = True


TEMPLATE_PROFILES = {
    "general": TemplateProfile(
        name="General project report",
        required_sections=("abstract", "introduction", "methodology", "results", "conclusion"),
        min_pages=10,
        max_pages=80,
    ),
    "academic": TemplateProfile(
        name="Academic B.Tech report",
        required_sections=(
            "abstract",
            "introduction",
            "literature review",
            "methodology",
            "results",
            "conclusion",
            "references",
        ),
        min_pages=30,
        max_pages=100,
    ),
}

CUSTOM_TEMPLATES: dict[str, TemplateProfile] = {}


def check_template(
    parsed: ParsedDocument,
    profile_name: str = "general",
) -> list[ReviewIssue]:
    profile = CUSTOM_TEMPLATES.get(
        profile_name,
        TEMPLATE_PROFILES.get(profile_name, TEMPLATE_PROFILES["general"]),
    )
    issues: list[ReviewIssue] = []
    normalized = parsed.text.lower()
    missing = [
        section
        for section in profile.required_sections
        if section not in normalized
    ]
    if missing:
        issues.append(
            ReviewIssue(
                module="structure",
                category="template_missing_section",
                severity="high" if len(missing) >= 3 else "medium",
                title=f"{profile.name}: required section missing",
                description=f"Missing: {', '.join(missing)}.",
                suggestion="Add the required section using the department template heading.",
                evidence=", ".join(missing),
                confidence=0.9,
            )
        )

    if parsed.page_count < profile.min_pages or parsed.page_count > profile.max_pages:
        issues.append(
            ReviewIssue(
                module="structure",
                category="template_page_limit",
                severity="medium",
                title="Report page count is outside template limits",
                description=(
                    f"Detected {parsed.page_count} pages; the profile allows "
                    f"{profile.min_pages}-{profile.max_pages}."
                ),
                suggestion="Adjust the report length or select the correct template profile.",
                evidence=str(parsed.page_count),
                confidence=0.8,
            )
        )

    if profile.require_table_captions and parsed.tables:
        caption_count = sum(
            1 for caption in parsed.captions if caption.lower().startswith("table")
        )
        if caption_count < len(parsed.tables):
            issues.append(
                ReviewIssue(
                    module="structure",
                    category="template_missing_table_caption",
                    severity="low",
                    title="Table caption may be missing",
                    description=(
                        f"Found {len(parsed.tables)} tables but only "
                        f"{caption_count} table captions."
                    ),
                    suggestion="Add a numbered caption above each table.",
                    evidence=str(len(parsed.tables)),
                    confidence=0.7,
                )
            )
    return issues


def register_custom_template(
    name: str,
    required_sections: list[str],
    min_pages: int,
    max_pages: int,
) -> None:
    CUSTOM_TEMPLATES[name] = TemplateProfile(
        name=name,
        required_sections=tuple(required_sections),
        min_pages=min_pages,
        max_pages=max_pages,
    )
