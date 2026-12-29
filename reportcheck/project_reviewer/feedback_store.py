import json
import os
import sqlite3
from datetime import datetime, timezone


DB_PATH = os.getenv("FEEDBACK_DB_PATH", "feedback.sqlite3")


def save_feedback(issue_id: str, feedback: str, comment: str = "") -> None:
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            issue_id TEXT NOT NULL,
            feedback TEXT NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "INSERT INTO feedback(issue_id, feedback, comment, created_at) "
        "VALUES (?, ?, ?, ?)",
        (
            issue_id,
            feedback,
            comment,
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    connection.commit()
    connection.close()


def list_feedback(limit: int = 100) -> list[dict[str, str]]:
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            issue_id TEXT NOT NULL,
            feedback TEXT NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    rows = connection.execute(
        "SELECT issue_id, feedback, comment, created_at FROM feedback "
        "ORDER BY feedback_id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    connection.close()
    return [
        {
            "issue_id": row[0],
            "feedback": row[1],
            "comment": row[2],
            "created_at": row[3],
        }
        for row in rows
    ]
