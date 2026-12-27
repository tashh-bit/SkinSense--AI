"""
SkinSense AI - Persistent User & Scan History Storage
Uses PostgreSQL when DATABASE_URL is configured (e.g. Neon / Supabase free tier),
and falls back to local data/users.json for offline development and pytest runs.
"""
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.config import settings

DB_PATH: Path = settings.DATA_DIR / "users.json"
_pg_initialized = False


def _get_pg_conn():
    """Returns a psycopg connection when DATABASE_URL is configured, else None (fails loudly in production)."""
    db_url = (settings.DATABASE_URL or "").strip()
    if not db_url:
        if os.environ.get("RENDER") or os.environ.get("ENV", "").lower() == "production" or os.environ.get("REQUIRE_DATABASE", "").lower() == "true":
            raise RuntimeError(
                "DATABASE_URL is required in production. Refusing to fall back to ephemeral data/users.json."
            )
        return None
    import psycopg
    from psycopg.rows import dict_row

    conn = psycopg.connect(db_url, row_factory=dict_row)
    global _pg_initialized
    if not _pg_initialized:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT DEFAULT '',
                    picture TEXT DEFAULT '',
                    google_id TEXT DEFAULT '',
                    auth_provider TEXT DEFAULT 'local',
                    created_at TEXT NOT NULL,
                    last_login_at TEXT DEFAULT ''
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_history (
                    id SERIAL PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    scan_json JSONB NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                """
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_scan_history_user_id ON scan_history(user_id, id DESC);"
            )
        conn.commit()
        _pg_initialized = True
    return conn


def _load_json_users() -> List[Dict[str, Any]]:
    if not DB_PATH.exists():
        return []
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_json_users(users: List[Dict[str, Any]]) -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2, ensure_ascii=False)


def _row_to_user(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "passwordHash": row.get("password_hash") or "",
        "picture": row.get("picture") or "",
        "googleId": row.get("google_id") or "",
        "authProvider": row.get("auth_provider") or "local",
        "createdAt": row.get("created_at") or "",
        "lastLoginAt": row.get("last_login_at") or "",
    }


def find_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    norm = email.lower().strip()
    conn = _get_pg_conn()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM users WHERE email = %s LIMIT 1;", (norm,))
                row = cur.fetchone()
                return _row_to_user(row) if row else None
        finally:
            conn.close()

    users = _load_json_users()
    return next((u for u in users if (u.get("email") or "").lower().strip() == norm), None)


def find_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    conn = _get_pg_conn()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM users WHERE id = %s LIMIT 1;", (user_id,))
                row = cur.fetchone()
                return _row_to_user(row) if row else None
        finally:
            conn.close()

    users = _load_json_users()
    return next((u for u in users if u.get("id") == user_id), None)


def find_user_by_email_or_google(email: str, google_id: str) -> Optional[Dict[str, Any]]:
    norm = email.lower().strip()
    conn = _get_pg_conn()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM users WHERE email = %s OR (google_id <> '' AND google_id = %s) LIMIT 1;",
                    (norm, google_id),
                )
                row = cur.fetchone()
                return _row_to_user(row) if row else None
        finally:
            conn.close()

    users = _load_json_users()
    return next(
        (u for u in users if (u.get("email") or "").lower().strip() == norm or (google_id and u.get("googleId") == google_id)),
        None,
    )


def upsert_user(user: Dict[str, Any]) -> Dict[str, Any]:
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    user.setdefault("createdAt", now_iso)
    user.setdefault("lastLoginAt", now_iso)
    user.setdefault("picture", "")
    user.setdefault("googleId", "")
    user.setdefault("authProvider", "local")

    conn = _get_pg_conn()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (id, name, email, password_hash, picture, google_id, auth_provider, created_at, last_login_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        email = EXCLUDED.email,
                        password_hash = CASE WHEN EXCLUDED.password_hash <> '' THEN EXCLUDED.password_hash ELSE users.password_hash END,
                        picture = CASE WHEN EXCLUDED.picture <> '' THEN EXCLUDED.picture ELSE users.picture END,
                        google_id = CASE WHEN EXCLUDED.google_id <> '' THEN EXCLUDED.google_id ELSE users.google_id END,
                        auth_provider = EXCLUDED.auth_provider,
                        last_login_at = EXCLUDED.last_login_at;
                    """,
                    (
                        user["id"],
                        user["name"],
                        user["email"].lower().strip(),
                        user.get("passwordHash", ""),
                        user.get("picture", ""),
                        user.get("googleId", ""),
                        user.get("authProvider", "local"),
                        user["createdAt"],
                        user["lastLoginAt"],
                    ),
                )
            conn.commit()
            return user
        finally:
            conn.close()

    users = _load_json_users()
    idx = next((i for i, u in enumerate(users) if u.get("id") == user["id"]), None)
    if idx is not None:
        existing_history = users[idx].get("history", [])
        merged = {**users[idx], **user}
        if "history" not in user:
            merged["history"] = existing_history
        users[idx] = merged
    else:
        user.setdefault("history", [])
        users.append(user)
    _save_json_users(users)
    return user


def get_user_history(user_id: str) -> List[Dict[str, Any]]:
    conn = _get_pg_conn()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT scan_json FROM scan_history WHERE user_id = %s ORDER BY id DESC LIMIT 100;",
                    (user_id,),
                )
                rows = cur.fetchall()
                return [row["scan_json"] for row in rows]
        finally:
            conn.close()

    user = find_user_by_id(user_id)
    if not user:
        return []
    return list(user.get("history") or [])


def add_user_history(user_id: str, scan: Dict[str, Any]) -> None:
    conn = _get_pg_conn()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO scan_history (user_id, scan_json) VALUES (%s, %s::jsonb);",
                    (user_id, json.dumps(scan)),
                )
            conn.commit()
            return
        finally:
            conn.close()

    users = _load_json_users()
    for u in users:
        if u.get("id") == user_id:
            history = u.get("history")
            if not isinstance(history, list):
                history = []
            history.insert(0, scan)
            u["history"] = history[:100]
            _save_json_users(users)
            return
