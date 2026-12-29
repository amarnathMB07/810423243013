import re

from project_reviewer.models import ParsedDocument


def check_abstract_vs_results(parsed: ParsedDocument) -> dict[str, object]:
    abstract = _section_text(parsed.text, "abstract", "introduction")
    results = _section_text(parsed.text, "results", "conclusion")
    abstract_numbers = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", abstract))
    result_numbers = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", results))
    missing = sorted(abstract_numbers - result_numbers)
    return {
        "status": "consistent" if not missing else "review_required",
        "abstract_numbers": sorted(abstract_numbers),
        "results_numbers": sorted(result_numbers),
        "missing_from_results": missing,
    }


def generate_viva_questions(parsed: ParsedDocument) -> list[str]:
    questions = [
        "What problem does this project solve, and why is it important?",
        "Which methodology did you use, and why did you choose it?",
        "What are the main limitations of your system?",
        "How do your results support your conclusions?",
        "What future improvements would you make?",
    ]
    section_names = [
        "methodology",
        "results",
        "conclusion",
        "abstract",
        "introduction",
    ]
    normalized = parsed.text.lower()
    for section in section_names:
        if re.search(rf"(?m)^\s*{section}(?:\s*[:.-]|\s*$)", normalized):
            questions.append(f"What does your {section} section contribute to the project?")
    return questions[:10]


def generate_viva_answers(parsed: ParsedDocument) -> list[dict[str, str]]:
    questions = generate_viva_questions(parsed)
    answers = []
    for question in questions:
        answers.append(
            {
                "question": question,
                "answer": (
                    "Use the report's methodology, results, limitations, and "
                    "conclusion sections to answer this question in your own words."
                ),
            }
        )
    return answers


def _section_text(text: str, start: str, end: str) -> str:
    pattern = rf"(?is)\b{start}\b\s*(?:[:.-]\s*)?(.*?)(?=\n\s*{end}\b)"
    match = re.search(pattern, text)
    return match.group(1) if match else ""
