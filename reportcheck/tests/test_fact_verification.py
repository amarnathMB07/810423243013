from project_reviewer.fact_verification import verify_claims


def test_fact_verifier_labels_supported_evidence():
    evidence = (
        "Python is a programming language.",
        "https://example.com/python",
        "Test source",
        "Python",
    )

    verdicts = verify_claims(
        "The system shows that Python is a programming language.",
        search_fn=lambda _: evidence,
    )

    assert verdicts[0].label == "supported"
    assert verdicts[0].evidence_url == "https://example.com/python"


def test_fact_verifier_labels_contradictory_evidence():
    evidence = (
        "Python is not a programming language.",
        "https://example.com/python",
        "Test source",
        "Python",
    )

    verdicts = verify_claims(
        "The system shows that Python is a programming language.",
        search_fn=lambda _: evidence,
    )

    assert verdicts[0].label == "contradicted"


def test_fact_verifier_uses_nli_classifier():
    evidence = (
        "Python is a programming language.",
        "https://example.com/python",
        "Test source",
        "Python",
    )

    verdicts = verify_claims(
        "The system shows that Python is a programming language.",
        search_fn=lambda _: evidence,
        nli_fn=lambda _, __: ("supported", 0.98),
    )

    assert verdicts[0].label == "supported"
    assert verdicts[0].method == "nli"
    assert verdicts[0].confidence == 0.98


def test_fact_verifier_records_nli_fallback():
    evidence = (
        "Python is a programming language.",
        "https://example.com/python",
        "Test source",
        "Python",
    )

    def unavailable_nli(_, __):
        raise ImportError("transformers is unavailable")

    verdicts = verify_claims(
        "The system shows that Python is a programming language.",
        search_fn=lambda _: evidence,
        nli_fn=unavailable_nli,
    )

    assert verdicts[0].method == "lexical_fallback"
    assert verdicts[0].nli_error


def test_fact_verifier_combines_multiple_sources():
    evidence_a = (
        "Python is a programming language.",
        "https://example.com/a",
        "Wikipedia",
        "Python",
    )
    evidence_b = (
        "Python is a general-purpose programming language.",
        "https://example.com/b",
        "Crossref",
        "Python",
    )

    verdicts = verify_claims(
        "The system shows that Python is a programming language.",
        search_fns=[lambda _: evidence_a, lambda _: evidence_b],
    )

    assert verdicts[0].source_count == 2


def test_fact_verifier_evidence_excerpt_uses_full_sentence():
    evidence = (
        "Python is a programming language. "
        "It is used for many applications.",
        "https://example.com/python",
        "Test source",
        "Python",
    )

    verdicts = verify_claims(
        "The system shows that Python is a programming language.",
        search_fn=lambda _: evidence,
    )

    assert verdicts[0].evidence_excerpt.endswith("applications.")
