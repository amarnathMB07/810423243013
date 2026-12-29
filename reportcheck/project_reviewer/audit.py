import json
import os
from datetime import datetime, timezone


AUDIT_LOG_PATH = os.getenv("AUDIT_LOG_PATH", "audit.jsonl")


def write_audit(event: str, details: dict[str, object]) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "details": details,
    }
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as file:
        file.write(json.dumps(entry) + "\n")
