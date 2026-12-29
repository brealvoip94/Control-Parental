"""Gestión de base de datos SQLite para el MVP de Control Parental."""

import hashlib
import os
import secrets
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DB_PATH = Path(__file__).parent / "parental_control.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, _ = stored_hash.split("$", 1)
    return secrets.compare_digest(_hash_password(password, salt), stored_hash)


def init_db() -> None:
    """Crea las tablas e inicializa valores por defecto si no existen."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target TEXT NOT NULL UNIQUE,
                rule_type TEXT NOT NULL CHECK(rule_type IN ('app', 'domain')),
                mode TEXT NOT NULL CHECK(mode IN ('allow', 'block', 'limit')),
                daily_limit_minutes INTEGER DEFAULT 0
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_date TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                category TEXT NOT NULL,
                item TEXT NOT NULL,
                duration_seconds INTEGER NOT NULL DEFAULT 0,
                action_taken TEXT DEFAULT ''
            )
            """
        )

        defaults = {
            "password_hash": _hash_password("admin123"),
            "daily_pc_limit_minutes": "180",
            "allowed_start_hour": "7",
            "allowed_end_hour": "21",
            "on_limit_action": "warn",  # warn | logout | shutdown
            "monitor_interval_seconds": "5",
        }
        for key, value in defaults.items():
            cur.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )
        conn.commit()


def get_setting(key: str, default: str = "") -> str:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        conn.commit()


def update_password(new_password: str) -> None:
    set_setting("password_hash", _hash_password(new_password))


def list_rules(rule_type: Optional[str] = None) -> List[sqlite3.Row]:
    with get_connection() as conn:
        if rule_type:
            return conn.execute(
                "SELECT * FROM rules WHERE rule_type = ? ORDER BY target",
                (rule_type,),
            ).fetchall()
        return conn.execute(
            "SELECT * FROM rules ORDER BY rule_type, target"
        ).fetchall()


def upsert_rule(
    target: str, rule_type: str, mode: str, daily_limit_minutes: int = 0
) -> None:
    cleaned = target.strip().lower()
    if not cleaned:
        return
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO rules (target, rule_type, mode, daily_limit_minutes)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(target) DO UPDATE SET
                rule_type = excluded.rule_type,
                mode = excluded.mode,
                daily_limit_minutes = excluded.daily_limit_minutes
            """,
            (cleaned, rule_type, mode, max(0, int(daily_limit_minutes))),
        )
        conn.commit()


def delete_rule(rule_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
        conn.commit()


def log_activity(
    category: str, item: str, duration_seconds: int = 0, action_taken: str = ""
) -> None:
    now = datetime.now()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO activity_logs
                (log_date, timestamp, category, item, duration_seconds, action_taken)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                now.strftime("%Y-%m-%d"),
                now.strftime("%Y-%m-%d %H:%M:%S"),
                category,
                item,
                int(duration_seconds),
                action_taken,
            ),
        )
        conn.commit()


def get_today_usage_seconds(category: str, item: Optional[str] = None) -> int:
    today = date.today().strftime("%Y-%m-%d")
    with get_connection() as conn:
        if item:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(duration_seconds), 0) AS total
                FROM activity_logs
                WHERE log_date = ? AND category = ? AND LOWER(item) = LOWER(?)
                """,
                (today, category, item),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(duration_seconds), 0) AS total
                FROM activity_logs
                WHERE log_date = ? AND category = ?
                """,
                (today, category),
            ).fetchone()
        return int(row["total"]) if row else 0


def get_recent_logs(limit: int = 100) -> List[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


def get_daily_summary() -> List[Tuple[str, str, int]]:
    today = date.today().strftime("%Y-%m-%d")
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT category, item, SUM(duration_seconds) AS total
            FROM activity_logs
            WHERE log_date = ? AND duration_seconds > 0
            GROUP BY category, item
            ORDER BY total DESC
            """,
            (today,),
        ).fetchall()
        return [(r["category"], r["item"], int(r["total"])) for r in rows]
