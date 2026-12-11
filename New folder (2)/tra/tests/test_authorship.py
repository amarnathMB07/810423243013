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
