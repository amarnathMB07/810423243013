import os

import requests

try:
    import language_tool_python
    from language_tool_python.utils import LanguageToolError
except ModuleNotFoundError:
    language_tool_python = None
    LanguageToolError = RuntimeError


_TOOL = None


def check_with_language_tool(text: str) -> tuple[list[dict[str, object]], str | None]:
    if os.getenv("LANGUAGE_TOOL_ENABLED", "true").lower() not in {"1", "true", "yes"}:
        return [], "LanguageTool is disabled by configuration."
    if language_tool_python is None:
        return [], "LanguageTool package is not installed."

    try:
        tool = _get_tool()
        matches = tool.check(text)
    except (LanguageToolError, OSError, RuntimeError, requests.RequestException) as error:
        return [], f"LanguageTool unavailable: {error}"

    result = []
    for match in matches[:50]:
        result.append(
            {
                "rule_id": match.ruleId,
                "category": match.ruleIssueType,
                "message": match.message,
                "replacements": match.replacements[:3],
                "offset": match.offset,
                "length": match.errorLength,
            }
        )
    return result, None


def _get_tool():
    global _TOOL
    if _TOOL is None:
        _TOOL = language_tool_python.LanguageTool("en-US")
    return _TOOL
