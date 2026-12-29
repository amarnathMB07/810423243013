from project_reviewer.authorship import assess_ai_use


def test_short_text_is_inconclusive():
    assessment = assess_ai_use("This is a short report.")

    assert assessment.assessment == "Inconclusive"
    assert assessment.confidence == "low"
    assert assessment.human_review_required is True


def test_long_text_returns_heuristic_assessment():
    text = (
        "The project uses a structured methodology. "
        "The project uses a structured methodology. "
    ) * 80

    assessment = assess_ai_use(text)

    assert 0 <= assessment.score <= 100
    assert assessment.assessment
    assert assessment.disclaimer


def test_provider_assessment_uses_calibrated_probability():
    assessment = assess_ai_use(
        "This is enough text.",
        provider_fn=lambda _: {
            "score": 0.82,
            "confidence": "high",
            "indicators": ["Provider evidence"],
        },
    )

    assert assessment.method == "provider"
    assert assessment.score == 82
    assert assessment.probability == 0.82


def test_section_scores_are_returned():
    text = (
        "Introduction\n"
        + ("The project uses a structured methodology. " * 90)
        + "\nConclusion\n"
        + ("The conclusion is clearly supported. " * 90)
    )

    assessment = assess_ai_use(text)

    assert assessment.section_scores
    assert "introduction" in assessment.section_scores


def test_provider_failure_falls_back_to_local():
    assessment = assess_ai_use(
        "This is a short report.",
        provider_fn=lambda _: (_ for _ in ()).throw(ValueError("provider failed")),
    )

    assert assessment.method == "calibrated_heuristic"
    assert assessment.provider_error
