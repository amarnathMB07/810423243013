from project_reviewer.citation_verification import verify_citations
from project_reviewer.models import ParsedDocument


def test_valid_doi_is_verified():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text=(
            "References\n"
            "Smith, J. (2024). Machine Learning Systems. "
            "Journal of AI. https://doi.org/10.1234/example"
        ),
    )
    metadata = {
        "title": "Machine Learning Systems",
        "authors": ["Smith"],
        "year": "2024",
        "journal": "Journal of AI",
    }

    verdicts = verify_citations(parsed, lookup_fn=lambda _: metadata)

    assert verdicts[0].status == "verified"
    assert verdicts[0].source_url == "https://doi.org/10.1234/example"


def test_unresolved_doi_is_reported():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text="References\nSmith, J. (2024). Example. DOI: 10.1234/missing",
    )

    verdicts = verify_citations(parsed, lookup_fn=lambda _: None)

    assert verdicts[0].status == "unresolved"
    assert verdicts[0].error


def test_mismatched_metadata_is_reported():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text="References\nSmith, J. (2024). Wrong title. DOI: 10.1234/example",
    )
    metadata = {
        "title": "Machine Learning Systems",
        "authors": ["Jones"],
        "year": "2020",
        "journal": "Different Journal",
    }

    verdicts = verify_citations(parsed, lookup_fn=lambda _: metadata)

    assert verdicts[0].status == "metadata_mismatch"
    assert {"title", "author", "year", "journal"} == set(
        verdicts[0].error.split(", ")
    )


def test_malformed_doi_is_reported():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text="References\nSmith, J. (2024). Example. DOI: 10.123/bad",
    )

    verdicts = verify_citations(parsed, lookup_fn=lambda _: None)

    assert verdicts[0].status == "malformed"
    assert verdicts[0].doi == "10.123/bad"


def test_fast_mode_marks_valid_doi_not_checked():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text="References\nSmith, J. (2024). Example. DOI: 10.1234/example",
    )

    verdicts = verify_citations(parsed, online=False)

    assert verdicts[0].status == "not_checked"


def test_citation_verifier_combines_sources():
    parsed = ParsedDocument(
        filename="report.docx",
        file_type="docx",
        text=(
            "References\n"
            "Smith, J. (2024). Machine Learning Systems. Journal of AI. "
            "DOI: 10.1234/example"
        ),
    )
    metadata = {
        "title": "Machine Learning Systems",
        "authors": ["Smith"],
        "year": "2024",
        "journal": "Journal of AI",
    }

    verdicts = verify_citations(
        parsed,
        lookup_fns=[lambda _: metadata, lambda _: metadata],
    )

    assert verdicts[0].status == "verified"
    assert verdicts[0].source_count == 2
