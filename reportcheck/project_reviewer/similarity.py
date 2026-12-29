import re
from collections import Counter


def similarity_score(text_a: str, text_b: str) -> dict[str, object]:
    terms_a = Counter(_terms(text_a))
    terms_b = Counter(_terms(text_b))
    overlap = sum((terms_a & terms_b).values())
    total = max(1, sum(terms_a.values()) + sum(terms_b.values()))
    cosine = overlap / total
    repeated = _n_grams(text_a, 5) & _n_grams(text_b, 5)
    return {
        "similarity_percent": round(min(100, cosine * 200), 2),
        "matching_5_gram_count": len(repeated),
        "status": "review_required" if repeated else "no_obvious_match",
    }


def _terms(text: str) -> list[str]:
    return [
        word.lower()
        for word in re.findall(r"[A-Za-z]{3,}", text)
    ]


def _n_grams(text: str, size: int) -> set[tuple[str, ...]]:
    terms = _terms(text)
    return {
        tuple(terms[index : index + size])
        for index in range(max(0, len(terms) - size + 1))
    }
