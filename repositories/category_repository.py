"""Database operations for expense categories and income sources."""

import sqlite3
from typing import Optional

from database import DatabaseError, DatabaseManager
from logging_config import get_logger
from models.category import ExpenseCategory, IncomeSource

logger = get_logger("repositories.category")


class CategoryRepository:
    """CRUD repository for `expense_categories` and `income_sources`."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Expense categories
    # ------------------------------------------------------------------

    @staticmethod
    def _row_to_category(row: sqlite3.Row) -> ExpenseCategory:
        return ExpenseCategory(
            id=int(row["id"]),
            name=str(row["name"]),
            icon=str(row["icon"]),
            color=str(row["color"]),
            is_default=bool(row["is_default"]),
        )

    def list_expense_categories(self) -> list[ExpenseCategory]:
        """Return all expense categories sorted with defaults/name order."""
        conn = self.db.connect()
        rows = conn.execute(
            """
            SELECT id, name, icon, color, is_default
            FROM expense_categories
            ORDER BY name COLLATE NOCASE ASC
            """
        ).fetchall()
        return [self._row_to_category(row) for row in rows]

    def get_expense_category_by_id(self, category_id: int) -> Optional[ExpenseCategory]:
        conn = self.db.connect()
        row = conn.execute(
            """
            SELECT id, name, icon, color, is_default
            FROM expense_categories
            WHERE id = ?
            """,
            (category_id,),
        ).fetchone()
        return self._row_to_category(row) if row else None

    def get_expense_category_by_name(self, name: str) -> Optional[ExpenseCategory]:
        conn = self.db.connect()
        row = conn.execute(
            """
            SELECT id, name, icon, color, is_default
            FROM expense_categories
            WHERE name = ? COLLATE NOCASE
            """,
            (name,),
        ).fetchone()
        return self._row_to_category(row) if row else None

    def create_expense_category(
        self, name: str, icon: str = "category", color: str = "#2563EB"
    ) -> ExpenseCategory:
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    """
                    INSERT INTO expense_categories (name, icon, color, is_default)
                    VALUES (?, ?, ?, 0)
                    """,
                    (name, icon, color),
                )
                category_id = int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Category '{name}' already exists.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed creating expense category '%s'", name)
            raise DatabaseError("Could not create category.") from exc

        created = self.get_expense_category_by_id(category_id)
        if created is None:
            raise DatabaseError("Created category could not be loaded.")
        return created

    def update_expense_category(
        self, category_id: int, name: str, icon: str, color: str
    ) -> ExpenseCategory:
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    """
                    UPDATE expense_categories
                    SET name = ?, icon = ?, color = ?
                    WHERE id = ?
                    """,
                    (name, icon, color, category_id),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Category not found.")
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Category '{name}' already exists.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed updating category id=%s", category_id)
            raise DatabaseError("Could not update category.") from exc

        updated = self.get_expense_category_by_id(category_id)
        if updated is None:
            raise DatabaseError("Updated category could not be loaded.")
        return updated

    def count_expenses_for_category(self, category_id: int) -> int:
        conn = self.db.connect()
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM expenses WHERE category_id = ?",
            (category_id,),
        ).fetchone()
        return int(row["cnt"]) if row else 0

    def delete_expense_category(self, category_id: int) -> None:
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    "DELETE FROM expense_categories WHERE id = ?",
                    (category_id,),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Category not found.")
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                "Cannot delete this category because expenses are assigned to it."
            ) from exc
        except sqlite3.Error as exc:
            logger.exception("Failed deleting category id=%s", category_id)
            raise DatabaseError("Could not delete category.") from exc

    # ------------------------------------------------------------------
    # Income sources
    # ------------------------------------------------------------------

    @staticmethod
    def _row_to_source(row: sqlite3.Row) -> IncomeSource:
        return IncomeSource(
            id=int(row["id"]),
            name=str(row["name"]),
            is_default=bool(row["is_default"]),
        )

    def list_income_sources(self) -> list[IncomeSource]:
        conn = self.db.connect()
        rows = conn.execute(
            """
            SELECT id, name, is_default
            FROM income_sources
            ORDER BY name COLLATE NOCASE ASC
            """
        ).fetchall()
        return [self._row_to_source(row) for row in rows]

    def get_income_source_by_id(self, source_id: int) -> Optional[IncomeSource]:
        conn = self.db.connect()
        row = conn.execute(
            "SELECT id, name, is_default FROM income_sources WHERE id = ?",
            (source_id,),
        ).fetchone()
        return self._row_to_source(row) if row else None

    def create_income_source(self, name: str) -> IncomeSource:
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    "INSERT INTO income_sources (name, is_default) VALUES (?, 0)",
                    (name,),
                )
                source_id = int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Income source '{name}' already exists.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed creating income source '%s'", name)
            raise DatabaseError("Could not create income source.") from exc

        created = self.get_income_source_by_id(source_id)
        if created is None:
            raise DatabaseError("Created income source could not be loaded.")
        return created

    def delete_income_source(self, source_id: int) -> None:
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    "DELETE FROM income_sources WHERE id = ?",
                    (source_id,),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Income source not found.")
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                "Cannot delete this source because income entries are assigned to it."
            ) from exc
        except sqlite3.Error as exc:
            logger.exception("Failed deleting income source id=%s", source_id)
            raise DatabaseError("Could not delete income source.") from exc
