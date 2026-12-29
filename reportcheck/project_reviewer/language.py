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
    api_url = os.getenv("LANGUAGE_TOOL_API_URL")
    if api_url:
        try:
            return _check_api(text, api_url), None
        except (requests.RequestException, ValueError, KeyError) as error:
            api_error = error
    else:
        api_error = None

    if language_tool_python is None:
        message = "LanguageTool package is not installed."
        if api_error:
            message += f" API fallback failed: {api_error}"
        return [], message

    try:
        return _check_local(text), None
    except (LanguageToolError, OSError, RuntimeError, requests.RequestException) as error:
        return [], f"LanguageTool unavailable: {error}"


def _get_tool():
    global _TOOL
    if _TOOL is None:
        _TOOL = language_tool_python.LanguageTool("en-US")
    return _TOOL


def _check_api(text: str, api_url: str) -> list[dict[str, object]]:
    result = []
    for chunk, offset in _chunks(text):
        response = requests.post(
            api_url,
            data={
                "text": chunk,
                "language": "en-US",
                "enabledOnly": "false",
            },
            timeout=25,
        )
        response.raise_for_status()
        for match in response.json().get("matches", []):
            rule = match.get("rule", {})
            result.append(
                {
                    "rule_id": rule.get("id", "LANGUAGE_TOOL"),
                    "category": rule.get("issueType", "style"),
                    "message": match.get("message", ""),
                    "replacements": [
                        replacement.get("value", "")
                        for replacement in match.get("replacements", [])[:3]
                    ],
                    "offset": offset + int(match.get("offset", 0)),
                    "length": int(match.get("length", 0)),
                }
            )
    return _deduplicate(result)


def _check_local(text: str) -> list[dict[str, object]]:
    tool = _get_tool()
    result = []
    for chunk, offset in _chunks(text):
        for match in tool.check(chunk):
            result.append(
                {
                    "rule_id": match.ruleId,
                    "category": match.ruleIssueType,
                    "message": match.message,
                    "replacements": match.replacements[:3],
                    "offset": offset + match.offset,
                    "length": match.errorLength,
                }
            )
    return _deduplicate(result)


def _chunks(text: str, max_chars: int = 5000):
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if end < len(text):
            boundaries = [
                text.rfind(". ", start, end),
                text.rfind("? ", start, end),
                text.rfind("! ", start, end),
                text.rfind("\n", start, end),
            ]
            boundary = max(boundaries)
            if boundary > start + 1000:
                end = boundary + 1
        yield text[start:end], start
        start = end


def _deduplicate(matches: list[dict[str, object]]) -> list[dict[str, object]]:
    seen = set()
    result = []
    for match in matches:
        key = (
            match["offset"],
            match["length"],
            match["rule_id"],
            match["message"],
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(match)
    return result
