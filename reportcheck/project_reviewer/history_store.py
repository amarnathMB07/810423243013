import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any


DB_PATH = os.getenv("HISTORY_DB_PATH", "report_history.sqlite3")
DATABASE_URL = os.getenv("DATABASE_URL")


def _connect():
    if DATABASE_URL:
        try:
            import psycopg2
        except ModuleNotFoundError:
            return _sqlite_connect()
        connection = psycopg2.connect(DATABASE_URL)
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS report_history (
                history_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                created_at TEXT NOT NULL,
                result TEXT NOT NULL
            )
            """
        )
        connection.commit()
        cursor.close()
        return connection
    return _sqlite_connect()


def _sqlite_connect():
    parent = os.path.dirname(os.path.abspath(DB_PATH))
    os.makedirs(parent, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS report_history (
            history_id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            created_at TEXT NOT NULL,
            result TEXT NOT NULL
        )
        """
    )
    return connection


def save_history(history_id: str, filename: str, result: dict[str, Any]) -> None:
    connection = _connect()
    try:
        created_at = datetime.now(timezone.utc).isoformat()
        if DATABASE_URL:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO report_history(history_id, filename, created_at, result) "
                "VALUES (%s, %s, %s, %s) "
                "ON CONFLICT(history_id) DO UPDATE SET result = EXCLUDED.result",
                (history_id, filename, created_at, json.dumps(result)),
            )
            cursor.close()
        else:
            connection.execute(
                "INSERT OR REPLACE INTO report_history(history_id, filename, created_at, result) "
                "VALUES (?, ?, ?, ?)",
                (history_id, filename, created_at, json.dumps(result)),
            )
        connection.commit()
    finally:
        connection.close()


def list_history(limit: int = 20) -> list[dict[str, Any]]:
    connection = _connect()
    try:
        if DATABASE_URL:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT history_id, filename, created_at FROM report_history "
                "ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
            rows = cursor.fetchall()
            cursor.close()
        else:
            rows = connection.execute(
                "SELECT history_id, filename, created_at FROM report_history "
                "ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {"history_id": row[0], "filename": row[1], "created_at": row[2]}
            for row in rows
        ]
    finally:
        connection.close()


def get_history(history_id: str) -> dict[str, Any] | None:
    connection = _connect()
    try:
        if DATABASE_URL:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT result FROM report_history WHERE history_id = %s",
                (history_id,),
            )
            row = cursor.fetchone()
            cursor.close()
        else:
            row = connection.execute(
                "SELECT result FROM report_history WHERE history_id = ?",
                (history_id,),
            ).fetchone()
        return json.loads(row[0]) if row else None
    finally:
        connection.close()
