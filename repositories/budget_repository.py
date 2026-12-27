"""Database operations for monthly budgets."""

import sqlite3
from typing import Optional

from database import DatabaseError, DatabaseManager, utc_now_iso
from logging_config import get_logger
from models.budget import Budget

logger = get_logger("repositories.budget")

_BASE_SELECT = """
    SELECT
        b.id,
        b.month,
        b.year,
        b.category_id,
        c.name AS category_name,
        c.color AS category_color,
        b.amount_paise,
        b.created_at,
        b.updated_at
    FROM budgets b
    LEFT JOIN expense_categories c ON c.id = b.category_id
"""


class BudgetRepository:
    """Parameterized CRUD operations for monthly total and category budgets."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    @staticmethod
    def _row_to_budget(row: sqlite3.Row) -> Budget:
        return Budget(
            id=int(row["id"]),
            month=int(row["month"]),
            year=int(row["year"]),
            category_id=int(row["category_id"]) if row["category_id"] is not None else None,
            category_name=str(row["category_name"]) if row["category_name"] is not None else None,
            category_color=str(row["category_color"]) if row["category_color"] is not None else None,
            amount_paise=int(row["amount_paise"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def create(
        self,
        month: int,
        year: int,
        amount_paise: int,
        category_id: Optional[int] = None,
    ) -> Budget:
        now = utc_now_iso()
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    """
                    INSERT INTO budgets (
                        month, year, category_id, amount_paise, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (month, year, category_id, amount_paise, now, now),
                )
                budget_id = int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                scope = "total monthly" if category_id is None else "category"
                raise ValueError(
                    f"A {scope} budget already exists for {month:02d}/{year}."
                ) from exc
            raise ValueError("Invalid budget amount, month, year, or category.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed creating budget")
            raise DatabaseError("Could not create budget.") from exc

        created = self.get_by_id(budget_id)
        if created is None:
            raise DatabaseError("Saved budget could not be loaded.")
        return created

    def get_by_id(self, budget_id: int) -> Optional[Budget]:
        conn = self.db.connect()
        row = conn.execute(
            f"{_BASE_SELECT} WHERE b.id = ?",
            (budget_id,),
        ).fetchone()
        return self._row_to_budget(row) if row else None

    def get_total_budget(self, month: int, year: int) -> Optional[Budget]:
        conn = self.db.connect()
        row = conn.execute(
            f"{_BASE_SELECT} WHERE b.month = ? AND b.year = ? AND b.category_id IS NULL",
            (month, year),
        ).fetchone()
        return self._row_to_budget(row) if row else None

    def list_for_month(self, month: int, year: int) -> list[Budget]:
        """Return total budget first (if set), then category budgets by name."""
        conn = self.db.connect()
        rows = conn.execute(
            f"""
            {_BASE_SELECT}
            WHERE b.month = ? AND b.year = ?
            ORDER BY (b.category_id IS NOT NULL) ASC, c.name COLLATE NOCASE ASC
            """,
            (month, year),
        ).fetchall()
        return [self._row_to_budget(row) for row in rows]

    def update(self, budget_id: int, amount_paise: int) -> Budget:
        now = utc_now_iso()
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    """
                    UPDATE budgets
                    SET amount_paise = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (amount_paise, now, budget_id),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Budget not found.")
        except sqlite3.IntegrityError as exc:
            raise ValueError("Budget amount must be greater than zero.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed updating budget id=%s", budget_id)
            raise DatabaseError("Could not update budget.") from exc

        updated = self.get_by_id(budget_id)
        if updated is None:
            raise DatabaseError("Updated budget could not be loaded.")
        return updated

    def delete(self, budget_id: int) -> None:
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    "DELETE FROM budgets WHERE id = ?",
                    (budget_id,),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Budget not found.")
        except sqlite3.Error as exc:
            logger.exception("Failed deleting budget id=%s", budget_id)
            raise DatabaseError("Could not delete budget.") from exc
