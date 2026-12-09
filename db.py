import json
import sqlite3
from datetime import datetime, timezone


def get_connection(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_queries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                scheme_name TEXT NOT NULL,
                policy_text TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                ai_mode TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        # handle existing local db created before user_id column was added
        cols = [row["name"] for row in conn.execute("PRAGMA table_info(policy_queries)").fetchall()]
        if "user_id" not in cols:
            conn.execute("ALTER TABLE policy_queries ADD COLUMN user_id INTEGER")
        conn.commit()


def create_user(db_path: str, name: str, email: str, password_hash: str) -> int:
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO users (name, email, password_hash, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (name.strip(), email.strip().lower(), password_hash, created_at),
        )
        conn.commit()
        return cursor.lastrowid


def get_user_by_email(db_path: str, email: str) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(db_path: str, user_id: int) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def save_policy_query(
    db_path: str,
    scheme_name: str,
    policy_text: str,
    result: dict,
    ai_mode: str,
    user_id: int | None = None,
) -> int:
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    payload = json.dumps(
        {
            "summary": result["summary"],
            "covered": result["covered"],
            "excluded": result["excluded"],
            "claim_steps": result["claim_steps"],
        }
    )

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO policy_queries (user_id, scheme_name, policy_text, summary_json, ai_mode, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, scheme_name, policy_text, payload, ai_mode, created_at),
        )
        conn.commit()
        return cursor.lastrowid


def _format_row(row: sqlite3.Row) -> dict:
    parsed = json.loads(row["summary_json"])
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "scheme_name": row["scheme_name"],
        "policy_text": row["policy_text"],
        "summary": parsed["summary"],
        "covered": parsed["covered"],
        "excluded": parsed["excluded"],
        "claim_steps": parsed["claim_steps"],
        "ai_mode": row["ai_mode"],
        "created_at": row["created_at"],
    }


def get_recent_queries(db_path: str, user_id: int | None = None, limit: int = 8) -> list[dict]:
    with get_connection(db_path) as conn:
        if user_id is not None:
            rows = conn.execute(
                """
                SELECT id, user_id, scheme_name, policy_text, summary_json, ai_mode, created_at
                FROM policy_queries
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, user_id, scheme_name, policy_text, summary_json, ai_mode, created_at
                FROM policy_queries
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [_format_row(row) for row in rows]


def get_query_by_id(db_path: str, query_id: int, user_id: int | None = None) -> dict | None:
    with get_connection(db_path) as conn:
        if user_id is not None:
            row = conn.execute(
                """
                SELECT id, user_id, scheme_name, policy_text, summary_json, ai_mode, created_at
                FROM policy_queries
                WHERE id = ? AND user_id = ?
                """,
                (query_id, user_id),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT id, user_id, scheme_name, policy_text, summary_json, ai_mode, created_at
                FROM policy_queries
                WHERE id = ?
                """,
                (query_id,),
            ).fetchone()
    return _format_row(row) if row else None


def delete_query(db_path: str, query_id: int, user_id: int | None = None) -> bool:
    with get_connection(db_path) as conn:
        if user_id is not None:
            cursor = conn.execute(
                "DELETE FROM policy_queries WHERE id = ? AND user_id = ?",
                (query_id, user_id),
            )
        else:
            cursor = conn.execute("DELETE FROM policy_queries WHERE id = ?", (query_id,))
        conn.commit()
        return cursor.rowcount > 0
