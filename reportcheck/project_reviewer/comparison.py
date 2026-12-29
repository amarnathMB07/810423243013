def compare_reviews(old: dict, new: dict) -> dict[str, object]:
    old_issues = {
        (issue.get("module"), issue.get("category"), issue.get("title"))
        for issue in old.get("issues", [])
    }
    new_issues = {
        (issue.get("module"), issue.get("category"), issue.get("title"))
        for issue in new.get("issues", [])
    }
    resolved = old_issues - new_issues
    introduced = new_issues - old_issues
    unchanged = old_issues & new_issues
    return {
        "old_quality_score": old.get("quality_score", 0),
        "new_quality_score": new.get("quality_score", 0),
        "quality_change": new.get("quality_score", 0) - old.get("quality_score", 0),
        "resolved_count": len(resolved),
        "introduced_count": len(introduced),
        "unchanged_count": len(unchanged),
        "resolved": [list(item) for item in sorted(resolved)],
        "introduced": [list(item) for item in sorted(introduced)],
        "unchanged": [list(item) for item in sorted(unchanged)],
    }
