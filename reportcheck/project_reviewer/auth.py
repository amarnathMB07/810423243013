import hashlib
import hmac
import json
import os
import sqlite3
import secrets
from datetime import datetime, timezone
from typing import Any


DB_PATH = os.getenv("AUTH_DB_PATH", "auth.sqlite3")
sessions: dict[str, str] = {}


def _connect():
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    return connection


def register(username: str, password: str, role: str = "student") -> dict[str, str]:
    username = username.strip().lower()
    if len(username) < 3 or len(password) < 8:
        raise ValueError("Username must be 3+ characters and password 8+ characters.")
    salt = secrets.token_hex(16)
    password_hash = _hash(password, salt)
    connection = _connect()
    try:
        connection.execute(
            "INSERT INTO users(username, password_hash, salt, role, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                username,
                password_hash,
                salt,
                role if role in {"student", "faculty"} else "student",
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        connection.commit()
    except sqlite3.IntegrityError as error:
        raise ValueError("Username already exists.") from error
    finally:
        connection.close()
    return {"username": username, "role": role}


def login(username: str, password: str) -> dict[str, str]:
    connection = _connect()
    try:
        row = connection.execute(
            "SELECT password_hash, salt, role FROM users WHERE username = ?",
            (username.strip().lower(),),
        ).fetchone()
    finally:
        connection.close()
    if not row or not hmac.compare_digest(row[0], _hash(password, row[1])):
        raise ValueError("Invalid username or password.")
    token = secrets.token_urlsafe(24)
    sessions[token] = username.strip().lower()
    return {"token": token, "username": username.strip().lower(), "role": row[2]}


def current_user(token: str) -> dict[str, str] | None:
    username = sessions.get(token)
    if not username:
        return None
    connection = _connect()
    try:
        row = connection.execute(
            "SELECT role FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    finally:
        connection.close()
    return {"username": username, "role": row[0]} if row else None


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200_000,
    ).hex()
