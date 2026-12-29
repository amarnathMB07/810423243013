import json
import os
import sqlite3
from typing import Any


DB_PATH = os.getenv("JOB_DB_PATH", "review_jobs.sqlite3")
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
            CREATE TABLE IF NOT EXISTS review_jobs (
                job_id TEXT PRIMARY KEY,
                state TEXT NOT NULL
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
        if DATABASE_URL:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO review_jobs(job_id, state) VALUES (%s, %s) "
                "ON CONFLICT(job_id) DO UPDATE SET state = EXCLUDED.state",
                (job_id, json.dumps(state)),
            )
            cursor.close()
        else:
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
        if DATABASE_URL:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT state FROM review_jobs WHERE job_id = %s",
                (job_id,),
            )
            row = cursor.fetchone()
            cursor.close()
        else:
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
