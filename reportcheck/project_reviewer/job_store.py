import json
import os
import sqlite3
from typing import Any


DB_PATH = os.getenv("JOB_DB_PATH", "review_jobs.sqlite3")


def _connect():
    parent = os.path.dirname(os.path.abspath(DB_PATH))
    os.makedirs(parent, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS review_jobs (
            job_id TEXT PRIMARY KEY,
            state TEXT NOT NULL
        )
        """
    )
    return connection


def set_job(job_id: str, state: dict[str, Any]) -> None:
    connection = _connect()
    try:
        connection.execute(
            "INSERT OR REPLACE INTO review_jobs(job_id, state) VALUES (?, ?)",
            (job_id, json.dumps(state)),
        )
        connection.commit()
    finally:
        connection.close()


def get_job(job_id: str) -> dict[str, Any] | None:
    connection = _connect()
    try:
        row = connection.execute(
            "SELECT state FROM review_jobs WHERE job_id = ?",
            (job_id,),
        ).fetchone()
        return json.loads(row[0]) if row else None
    finally:
        connection.close()


def update_job(job_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    state = get_job(job_id) or {}
    state.update(updates)
    set_job(job_id, state)
    return state
