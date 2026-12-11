import re
import os
from collections import Counter
from collections.abc import Callable
from typing import Any

import requests

from project_reviewer.models import AuthorshipAssessment


TRANSITIONS = {
    "additionally",
    "moreover",
    "furthermore",
    "therefore",
    "consequently",
    "however",
    "nevertheless",
}


def assess_ai_use(
    text: str,
    provider_fn: Callable[[str], dict[str, Any] | None] | None = None,
) -> AuthorshipAssessment:
    provider_fn = provider_fn or (
        _configured_provider if os.getenv("AI_DETECTION_API_URL") else None
    )
    if provider_fn is not None:
        try:
            provider_result = provider_fn(text)
            if provider_result:
                return _provider_assessment(provider_result)
        except (requests.RequestException, ValueError, KeyError) as error:
            provider_error = f"AI-use provider unavailable: {error}"
        else:
            provider_error = "AI-use provider returned no result."
    else:
        provider_error = ""

    sections = _section_texts(text)
    section_scores = {
        name: _heuristic_score(section)
        for name, section in sections.items()
    }
    meaningful_scores = [
        score for score in section_scores.values() if score is not None
    ]
    if not meaningful_scores:
        return AuthorshipAssessment(
            score=50,
            assessment="Inconclusive",
            confidence="low",
            human_review_required=True,
            indicators=["The text is too short for a reliable AI-use estimate."],
            method="calibrated_heuristic",
            probability=0.5,
            provider_error=provider_error,
        )
    score = round(sum(meaningful_scores) / max(1, len(meaningful_scores)))
    probability = score / 100
    confidence = _confidence(text, meaningful_scores)

    indicators = _indicators(text)
    assessment = _assessment(score)
    return AuthorshipAssessment(
        score=score,
        assessment=assessment,
        confidence=confidence,
        human_review_required=True,
        indicators=indicators,
        method="calibrated_heuristic",
        section_scores={name: value for name, value in section_scores.items() if value is not None},
        probability=probability,
        provider_error=provider_error,
    )


def _heuristic_score(text: str) -> int | None:
    words = re.findall(r"[A-Za-z]+", text.lower())
    sentences = [sentence.strip() for sentence in re.split(r"[.!?]+", text) if sentence.strip()]
    if len(words) < 120 or len(sentences) < 4:
        return None

    sentence_lengths = [len(sentence.split()) for sentence in sentences]
    average_length = sum(sentence_lengths) / len(sentence_lengths)
    variance = sum((length - average_length) ** 2 for length in sentence_lengths) / len(
        sentence_lengths
    )
    normalized_variance = variance / max(1, average_length)

    trigrams = [
        tuple(words[index : index + 3]) for index in range(max(0, len(words) - 2))
    ]
    trigram_counts = Counter(trigrams)
    repeated_ratio = sum(count - 1 for count in trigram_counts.values() if count > 1) / max(
        1, len(trigrams)
    )
    transition_ratio = sum(word in TRANSITIONS for word in words) / len(words)

    score = 18
    if normalized_variance < 0.35:
        score += 18
    if repeated_ratio > 0.015:
        score += 15
    if transition_ratio > 0.02:
        score += 12
    if average_length >= 22:
        score += 10
    if len(words) >= 800:
        score += 7

    type_token_ratio = len(set(words)) / max(1, len(words))
    if type_token_ratio < 0.42:
        score += 10
    if type_token_ratio > 0.72:
        score -= 10
    return max(0, min(100, score))


def _section_texts(text: str) -> dict[str, str]:
    sections = re.split(
        r"(?im)^(abstract|introduction|literature review|methodology|results|discussion|conclusion|references)\s*$",
        text,
    )
    result: dict[str, str] = {}
    if len(sections) <= 1:
        result["report"] = text
        return result
    for index in range(1, len(sections), 2):
        name = sections[index].strip().lower()
        content = sections[index + 1] if index + 1 < len(sections) else ""
        result[name] = content
    return result


def _confidence(text: str, scores: list[int]) -> str:
    words = len(re.findall(r"[A-Za-z]+", text))
    if words >= 800 and len(scores) >= 3:
        return "medium"
    if words >= 250 and scores:
        return "low"
    return "very_low"


def _indicators(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z]+", text.lower())
    sentences = [sentence.strip() for sentence in re.split(r"[.!?]+", text) if sentence.strip()]
    if len(words) < 120 or len(sentences) < 4:
        return ["The text is too short for a reliable AI-use estimate."]
    indicators = []
    sentence_lengths = [len(sentence.split()) for sentence in sentences]
    average = sum(sentence_lengths) / len(sentence_lengths)
    variance = sum((length - average) ** 2 for length in sentence_lengths) / len(sentence_lengths)
    if variance / max(1, average) < 0.35:
        indicators.append("Sentence lengths are unusually uniform.")
    type_token_ratio = len(set(words)) / max(1, len(words))
    if type_token_ratio < 0.42:
        indicators.append("Vocabulary repetition is unusually high.")
    if type_token_ratio > 0.72:
        indicators.append("Vocabulary diversity is unusually high.")
    transition_ratio = sum(word in TRANSITIONS for word in words) / max(1, len(words))
    if transition_ratio > 0.02:
        indicators.append("Formal transition words occur frequently.")
    return indicators or ["No strong AI-associated pattern was detected."]


def _assessment(score: int) -> str:
    if score >= 75:
        return "Strong AI-use indicators"
    if score >= 55:
        return "Moderate AI-use indicators"
    if score >= 35:
        return "Mixed or inconclusive"
    return "Low AI-use indicators"


def _configured_provider(text: str) -> dict[str, Any] | None:
    import os

    url = os.getenv("AI_DETECTION_API_URL")
    if not url:
        return None
    api_key = os.getenv("AI_DETECTION_API_KEY")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    response = requests.post(url, json={"text": text}, headers=headers, timeout=12)
    response.raise_for_status()
    return response.json()


def _provider_assessment(result: dict[str, Any]) -> AuthorshipAssessment:
    raw_score = float(result.get("score", result.get("ai_probability", 50)))
    score = round(raw_score * 100 if raw_score <= 1 else raw_score)
    score = max(0, min(100, score))
    return AuthorshipAssessment(
        score=score,
        assessment=_assessment(score),
        confidence=str(result.get("confidence", "medium")),
        human_review_required=True,
        indicators=[str(item) for item in result.get("indicators", [])],
        method="provider",
        probability=score / 100,
        disclaimer="Provider output is an estimate and requires human review.",
    )
