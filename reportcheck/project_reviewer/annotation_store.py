import json
import os
import sqlite3
from datetime import datetime, timezone


DB_PATH = os.getenv("ANNOTATION_DB_PATH", "annotations.sqlite3")


def save_annotation(history_id: str, issue_id: int, comment: str) -> None:
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS annotations (
            annotation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            history_id TEXT NOT NULL,
            issue_id INTEGER NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "INSERT INTO annotations(history_id, issue_id, comment, created_at) "
        "VALUES (?, ?, ?, ?)",
        (
            history_id,
            issue_id,
            comment,
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    connection.commit()
    connection.close()


def list_annotations(history_id: str) -> list[dict[str, object]]:
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS annotations (
            annotation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            history_id TEXT NOT NULL,
            issue_id INTEGER NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    rows = connection.execute(
        "SELECT issue_id, comment, created_at FROM annotations "
        "WHERE history_id = ? ORDER BY annotation_id",
        (history_id,),
    ).fetchall()
    connection.close()
    return [
        {"issue_id": row[0], "comment": row[1], "created_at": row[2]}
        for row in rows
    ]
