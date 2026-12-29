import re
from collections import Counter


def answer_report_question(
    report_text: str,
    question: str,
    pages: list[str] | None = None,
) -> dict[str, object]:
    pages = pages or [report_text]
    question_terms = _terms(question)
    if not question_terms:
        return {
            "answer": "Please ask a specific question about the report.",
            "source_page": None,
            "confidence": 0.0,
            "evidence": "",
        }

    sentences = []
    for page_number, page in enumerate(pages, start=1):
        for sentence in re.split(r"(?<=[.!?])\s+", page):
            sentence = sentence.strip()
            if len(sentence.split()) >= 4:
                sentences.append((page_number, sentence))

    ranked = sorted(
        sentences,
        key=lambda item: _score(question_terms, item[1]),
        reverse=True,
    )
    top = ranked[:3]
    if not top or _score(question_terms, top[0][1]) <= 0:
        return {
            "answer": "The report does not contain enough evidence for this question.",
            "source_page": None,
            "confidence": 0.0,
            "evidence": "",
        }

    page_number, evidence = top[0]
    confidence = min(0.95, 0.35 + _score(question_terms, evidence) * 0.15)
    answer = _summarize_question(question, evidence)
    return {
        "answer": answer,
        "source_page": page_number,
        "confidence": confidence,
        "evidence": evidence,
    }


def _terms(text: str) -> set[str]:
    stop = {
        "what",
        "which",
        "where",
        "when",
        "does",
        "did",
        "the",
        "this",
        "that",
        "your",
        "report",
        "about",
        "how",
    }
    return {
        word.lower()
        for word in re.findall(r"[A-Za-z]{3,}", text)
        if word.lower() not in stop
    }


def _score(question_terms: set[str], sentence: str) -> float:
    sentence_terms = _terms(sentence)
    overlap = question_terms & sentence_terms
    return len(overlap) / max(1, len(question_terms))


def _summarize_question(question: str, evidence: str) -> str:
    lower = question.lower()
    if "summary" in lower or "summarize" in lower:
        return evidence[:500]
    if "limitation" in lower:
        return f"Reported limitation evidence: {evidence}"
    if "result" in lower or "finding" in lower:
        return f"Relevant result/finding evidence: {evidence}"
    if "method" in lower or "methodology" in lower:
        return f"Relevant methodology evidence: {evidence}"
    return f"Based on the report: {evidence}"
