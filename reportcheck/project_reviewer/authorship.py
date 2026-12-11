import re
from collections import Counter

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


def assess_ai_use(text: str) -> AuthorshipAssessment:
    words = re.findall(r"[A-Za-z]+", text.lower())
    sentences = [sentence.strip() for sentence in re.split(r"[.!?]+", text) if sentence.strip()]
    if len(words) < 120 or len(sentences) < 4:
        return AuthorshipAssessment(
            score=50,
            assessment="Inconclusive",
            confidence="low",
            human_review_required=True,
            indicators=["The text is too short for a reliable heuristic estimate."],
        )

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

    score = 0
    indicators = []
    if normalized_variance < 0.35:
        score += 25
        indicators.append("Sentence lengths are unusually uniform.")
    if repeated_ratio > 0.015:
        score += 25
        indicators.append("Repeated phrase patterns were detected.")
    if transition_ratio > 0.02:
        score += 20
        indicators.append("Formal transition words occur frequently.")
    if average_length >= 22:
        score += 15
        indicators.append("Sentences are consistently long.")
    if len(words) >= 800:
        score += 15
        indicators.append("There is enough text for a stronger heuristic estimate.")

    if score >= 65:
        assessment = "Likely AI-assisted or AI-generated"
    elif score >= 40:
        assessment = "Mixed or uncertain"
    else:
        assessment = "Likely human-written patterns"

    confidence = "medium" if len(words) >= 800 else "low"
    return AuthorshipAssessment(
        score=min(100, score),
        assessment=assessment,
        confidence=confidence,
        human_review_required=True,
        indicators=indicators or ["No strong AI-associated pattern was detected."],
    )
