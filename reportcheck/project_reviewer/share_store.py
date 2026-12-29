import os
import sqlite3
import secrets
from datetime import datetime, timezone


DB_PATH = os.getenv("SHARE_DB_PATH", "shares.sqlite3")


def create_share(history_id: str) -> str:
    token = secrets.token_urlsafe(18)
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS shares (
            token TEXT PRIMARY KEY,
            history_id TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "INSERT INTO shares(token, history_id, created_at) VALUES (?, ?, ?)",
        (token, history_id, datetime.now(timezone.utc).isoformat()),
    )
    connection.commit()
    connection.close()
    return token


def get_shared_history(token: str) -> str | None:
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS shares (
            token TEXT PRIMARY KEY,
            history_id TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    row = connection.execute(
        "SELECT history_id FROM shares WHERE token = ?",
        (token,),
    ).fetchone()
    connection.close()
    return row[0] if row else None
