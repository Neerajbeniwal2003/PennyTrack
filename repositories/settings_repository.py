"""Database operations for persisted application settings."""

import sqlite3
from typing import Optional

from database import DatabaseError, DatabaseManager, utc_now_iso
from logging_config import get_logger

logger = get_logger("repositories.settings")


class SettingsRepository:
    """Simple key-value store backed by SQLite `app_settings`."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        conn = self.db.connect()
        row = conn.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (key,),
        ).fetchone()
        return str(row["value"]) if row else default

    def get_all(self) -> dict[str, str]:
        conn = self.db.connect()
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        return {str(row["key"]): str(row["value"]) for row in rows}

    def set(self, key: str, value: str) -> None:
        now = utc_now_iso()
        try:
            with self.db.transaction() as tx:
                tx.execute(
                    """
                    INSERT INTO app_settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        updated_at = excluded.updated_at
                    """,
                    (key, value, now),
                )
        except sqlite3.Error as exc:
            logger.exception("Failed saving setting '%s'", key)
            raise DatabaseError("Could not save setting.") from exc
