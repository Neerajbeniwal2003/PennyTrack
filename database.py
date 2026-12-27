"""SQLite database management, platform-safe storage, and schema migrations.

Key design choices:
- Monetary columns use `INTEGER` storing exact paise (never `REAL`/float).
- `CHECK (amount_paise > 0)` enforces positive amounts inside SQLite itself.
- `PRAGMA foreign_keys = ON` is enabled on every connection so relationships
  between expenses, categories, income, sources, and budgets stay valid.
- Database paths are resolved from `FLET_APP_STORAGE_DATA` (Android/Flet) or
  the operating system's standard user-data directory — never a temp folder
  and never assuming the current working directory.
- Incremental schema migrations protect existing user data across upgrades.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import sys
from typing import Iterator, Optional

from constants import (
    DEFAULT_BUDGET_LIMIT_PERCENT,
    DEFAULT_BUDGET_WARNING_PERCENT,
    DEFAULT_CURRENCY_CODE,
    DEFAULT_EXPENSE_CATEGORIES,
    DEFAULT_INCOME_SOURCES,
)
from logging_config import get_logger

logger = get_logger("database")

DATABASE_FILENAME = "pennytrack.db"
CURRENT_SCHEMA_VERSION = 1

# Every valid PennyTrack database must contain these tables.
REQUIRED_TABLES = {
    "expense_categories",
    "income_sources",
    "expenses",
    "income",
    "budgets",
    "app_settings",
}


class DatabaseError(RuntimeError):
    """Raised when a database operation fails in a user-reportable way."""


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO-8601 string."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_app_data_dir() -> Path:
    """Return a persistent, platform-appropriate directory for PennyTrack data.

    Resolution order:
    1. `FLET_APP_STORAGE_DATA` (set automatically on Android and Flet packages).
    2. OS-standard per-user data directory on desktop platforms:
       - Windows: `%LOCALAPPDATA%/PennyTrack` (or `%APPDATA%/PennyTrack`)
       - macOS: `~/Library/Application Support/PennyTrack`
       - Linux/other: `$XDG_DATA_HOME/pennytrack` (or `~/.local/share/pennytrack`)
    """
    flet_storage = os.environ.get("FLET_APP_STORAGE_DATA")
    if flet_storage:
        data_dir = Path(flet_storage)
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        data_dir = (Path(base) if base else Path.home()) / "PennyTrack"
    elif sys.platform == "darwin":
        data_dir = Path.home() / "Library" / "Application Support" / "PennyTrack"
    else:
        xdg_data = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg_data) if xdg_data else (Path.home() / ".local" / "share")
        data_dir = base / "pennytrack"

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_default_db_path() -> Path:
    """Return the default persistent SQLite database file path."""
    return get_app_data_dir() / DATABASE_FILENAME


class DatabaseManager:
    """Owns the SQLite database path, connection setup, migrations, and backup.

    A single persistent connection is reused carefully for desktop/mobile
    responsiveness, with WAL journaling (when supported) and foreign key
    enforcement enabled on every open connection.
    """

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else get_default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None

    def connect(self) -> sqlite3.Connection:
        """Open (or return the active) SQLite connection with safety pragmas."""
        if self._conn is None:
            try:
                conn = sqlite3.connect(
                    str(self.db_path),
                    timeout=10.0,
                    check_same_thread=False,
                )
                conn.row_factory = sqlite3.Row
                # Enforce foreign keys on every connection (SQLite disables
                # them by default unless this PRAGMA is executed).
                conn.execute("PRAGMA foreign_keys = ON;")
                try:
                    conn.execute("PRAGMA journal_mode = WAL;")
                except sqlite3.Error:
                    # Fall back silently on filesystems that disallow WAL.
                    pass
                self._conn = conn
            except sqlite3.Error as exc:
                logger.exception("Failed to connect to database at %s", self.db_path)
                raise DatabaseError(
                    "Unable to open the PennyTrack database."
                ) from exc
        return self._conn

    def close(self) -> None:
        """Close the active SQLite connection safely if open."""
        if self._conn is not None:
            try:
                self._conn.close()
            except sqlite3.Error:
                logger.exception("Error closing database connection")
            finally:
                self._conn = None

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run one or more SQL statements atomically.

        Commits on success and rolls back automatically if any exception
        occurs so the database is never left partially updated.
        """
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        except Exception:
            conn.rollback()
            raise

    def initialize(self) -> None:
        """Create schema tables, apply pending migrations, and seed defaults."""
        conn = self.connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

            current_version = self._get_schema_version(conn)
            if current_version < 1:
                self._apply_migration_v1(conn)
                current_version = 1

            # Future migrations can be added as `if current_version < 2: ...`
            logger.info(
                "Database ready at %s (schema v%d)", self.db_path, current_version
            )
        except sqlite3.Error as exc:
            logger.exception("Database initialization failed")
            raise DatabaseError(
                "Failed to initialize the PennyTrack database."
            ) from exc

    def _get_schema_version(self, conn: sqlite3.Connection) -> int:
        row = conn.execute(
            "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
        ).fetchone()
        return int(row["version"]) if row else 0

    def _apply_migration_v1(self, conn: sqlite3.Connection) -> None:
        """Create all initial tables, constraints, indexes, and default seeds."""
        with self.transaction() as tx:
            tx.execute(
                """
                CREATE TABLE IF NOT EXISTS expense_categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    icon TEXT NOT NULL DEFAULT 'category',
                    color TEXT NOT NULL DEFAULT '#2563EB',
                    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1))
                )
                """
            )
            tx.execute(
                """
                CREATE TABLE IF NOT EXISTS income_sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1))
                )
                """
            )
            tx.execute(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                    category_id INTEGER NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    transaction_date TEXT NOT NULL,
                    payment_method TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (category_id)
                        REFERENCES expense_categories(id)
                        ON DELETE RESTRICT
                )
                """
            )
            tx.execute(
                """
                CREATE TABLE IF NOT EXISTS income (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                    source_id INTEGER NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    transaction_date TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (source_id)
                        REFERENCES income_sources(id)
                        ON DELETE RESTRICT
                )
                """
            )
            tx.execute(
                """
                CREATE TABLE IF NOT EXISTS budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
                    year INTEGER NOT NULL CHECK (year BETWEEN 2000 AND 2100),
                    category_id INTEGER,
                    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (category_id)
                        REFERENCES expense_categories(id)
                        ON DELETE CASCADE
                )
                """
            )
            tx.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

            # Indexes for fast date, category, source, and monthly budget queries.
            tx.execute(
                "CREATE INDEX IF NOT EXISTS idx_expenses_date "
                "ON expenses(transaction_date)"
            )
            tx.execute(
                "CREATE INDEX IF NOT EXISTS idx_expenses_category "
                "ON expenses(category_id)"
            )
            tx.execute(
                "CREATE INDEX IF NOT EXISTS idx_income_date "
                "ON income(transaction_date)"
            )
            tx.execute(
                "CREATE INDEX IF NOT EXISTS idx_income_source "
                "ON income(source_id)"
            )
            tx.execute(
                "CREATE INDEX IF NOT EXISTS idx_budgets_year_month "
                "ON budgets(year, month)"
            )

            # SQLite treats NULL values as distinct in normal UNIQUE constraints,
            # so two partial unique indexes prevent duplicate total budgets AND
            # duplicate category budgets for the same year and month.
            tx.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_budgets_total_unique
                ON budgets(year, month)
                WHERE category_id IS NULL
                """
            )
            tx.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_budgets_category_unique
                ON budgets(year, month, category_id)
                WHERE category_id IS NOT NULL
                """
            )

            # Seed default expense categories (idempotent with INSERT OR IGNORE).
            for name, icon, color in DEFAULT_EXPENSE_CATEGORIES:
                tx.execute(
                    """
                    INSERT OR IGNORE INTO expense_categories (name, icon, color, is_default)
                    VALUES (?, ?, ?, 1)
                    """,
                    (name, icon, color),
                )

            # Seed default income sources.
            for name in DEFAULT_INCOME_SOURCES:
                tx.execute(
                    """
                    INSERT OR IGNORE INTO income_sources (name, is_default)
                    VALUES (?, 1)
                    """,
                    (name,),
                )

            # Seed default application settings.
            now = utc_now_iso()
            default_settings = {
                "currency_code": DEFAULT_CURRENCY_CODE,
                "theme_mode": "light",
                "default_category_name": "Food",
                "budget_warning_percent": str(DEFAULT_BUDGET_WARNING_PERCENT),
                "budget_limit_percent": str(DEFAULT_BUDGET_LIMIT_PERCENT),
            }
            for key, value in default_settings.items():
                tx.execute(
                    """
                    INSERT OR IGNORE INTO app_settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    """,
                    (key, value, now),
                )

            tx.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (1, ?)",
                (now,),
            )

    # ------------------------------------------------------------------
    # Backup and validated restore helpers
    # ------------------------------------------------------------------

    def backup_to(self, destination: Path | str) -> Path:
        """Create a consistent online SQLite backup using the built-in backup API."""
        dest_path = Path(destination)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        # Prevent backing up directly on top of the live database file.
        if dest_path.resolve() == self.db_path.resolve():
            raise DatabaseError("Backup destination must differ from the active database.")

        source_conn = self.connect()
        try:
            dest_conn = sqlite3.connect(str(dest_path))
            try:
                source_conn.backup(dest_conn)
            finally:
                dest_conn.close()
            logger.info("Database backup created at %s", dest_path)
            return dest_path
        except sqlite3.Error as exc:
            logger.exception("Database backup failed to %s", dest_path)
            raise DatabaseError("Could not create database backup.") from exc

    @staticmethod
    def validate_backup_file(backup_path: Path | str) -> None:
        """Verify that `backup_path` is a healthy PennyTrack SQLite database.

        Checks:
        1. File exists and is non-empty.
        2. Starts with the standard SQLite header signature.
        3. Passes `PRAGMA integrity_check`.
        4. Contains all required PennyTrack tables.
        """
        path = Path(backup_path)
        if not path.exists() or not path.is_file():
            raise DatabaseError("The selected backup file does not exist.")
        if path.stat().st_size < 100:
            raise DatabaseError("The selected file is not a valid SQLite database.")

        try:
            with path.open("rb") as fh:
                header = fh.read(16)
        except OSError as exc:
            raise DatabaseError("Unable to read the selected backup file.") from exc

        if header != b"SQLite format 3\x00":
            raise DatabaseError("The selected file is not a valid SQLite database.")

        check_conn: Optional[sqlite3.Connection] = None
        try:
            # Use as_uri() so paths with spaces, #, ?, or % (including Android
            # storage/cache paths) are properly percent-encoded for SQLite URIs.
            check_conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
            integrity_row = check_conn.execute("PRAGMA integrity_check;").fetchone()
            if not integrity_row or integrity_row[0] != "ok":
                raise DatabaseError("The backup database failed integrity checks.")

            table_rows = check_conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
            found_tables = {row[0] for row in table_rows}
            missing = REQUIRED_TABLES - found_tables
            if missing:
                raise DatabaseError(
                    "The backup file is missing required PennyTrack tables."
                )
        except DatabaseError:
            raise
        except sqlite3.Error as exc:
            logger.exception("Backup validation failed for %s", path)
            raise DatabaseError("Could not verify the selected backup file.") from exc
        finally:
            if check_conn is not None:
                check_conn.close()

    def restore_from(self, backup_path: Path | str) -> Optional[Path]:
        """Validate `backup_path`, save a safety backup, and restore safely.

        Returns the path to the automatic safety backup created before restoring
        so users never lose data accidentally.
        """
        src_path = Path(backup_path)
        self.validate_backup_file(src_path)

        if src_path.resolve() == self.db_path.resolve():
            raise DatabaseError("Cannot restore a database onto itself.")

        safety_backup_path: Optional[Path] = None
        if self.db_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safety_dir = self.db_path.parent / "backups"
            safety_dir.mkdir(parents=True, exist_ok=True)
            safety_backup_path = safety_dir / f"pre_restore_{timestamp}.db"
            self.backup_to(safety_backup_path)

        src_conn: Optional[sqlite3.Connection] = None
        try:
            target_conn = self.connect()
            src_conn = sqlite3.connect(f"{src_path.resolve().as_uri()}?mode=ro", uri=True)
            src_conn.backup(target_conn)
            target_conn.execute("PRAGMA foreign_keys = ON;")
            logger.info("Database restored from %s", src_path)
            return safety_backup_path
        except sqlite3.Error as exc:
            logger.exception("Database restore failed from %s", src_path)
            raise DatabaseError(
                "Restore failed. Your previous data is safe."
            ) from exc
        finally:
            if src_conn is not None:
                src_conn.close()
