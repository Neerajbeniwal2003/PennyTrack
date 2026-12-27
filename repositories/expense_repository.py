"""Database operations for expense records."""

import sqlite3
from typing import Optional

from database import DatabaseError, DatabaseManager, utc_now_iso
from logging_config import get_logger
from models.expense import Expense

logger = get_logger("repositories.expense")

_BASE_SELECT = """
    SELECT
        e.id,
        e.amount_paise,
        e.category_id,
        c.name AS category_name,
        c.icon AS category_icon,
        c.color AS category_color,
        e.description,
        e.transaction_date,
        e.payment_method,
        e.created_at,
        e.updated_at
    FROM expenses e
    INNER JOIN expense_categories c ON c.id = e.category_id
"""


class ExpenseRepository:
    """Parameterized CRUD and aggregate queries for the `expenses` table."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    @staticmethod
    def _row_to_expense(row: sqlite3.Row) -> Expense:
        return Expense(
            id=int(row["id"]),
            amount_paise=int(row["amount_paise"]),
            category_id=int(row["category_id"]),
            category_name=str(row["category_name"]),
            category_icon=str(row["category_icon"]),
            category_color=str(row["category_color"]),
            description=str(row["description"]),
            transaction_date=str(row["transaction_date"]),
            payment_method=str(row["payment_method"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def create(
        self,
        amount_paise: int,
        category_id: int,
        description: str,
        transaction_date: str,
        payment_method: str = "",
    ) -> Expense:
        """Insert a new expense record and return the saved `Expense`."""
        now = utc_now_iso()
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    """
                    INSERT INTO expenses (
                        amount_paise, category_id, description,
                        transaction_date, payment_method, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        amount_paise,
                        category_id,
                        description,
                        transaction_date,
                        payment_method,
                        now,
                        now,
                    ),
                )
                expense_id = int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            logger.warning("Expense insert rejected by constraint: %s", exc)
            raise ValueError("Invalid expense amount or category.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed to insert expense")
            raise DatabaseError("Could not save expense.") from exc

        created = self.get_by_id(expense_id)
        if created is None:
            raise DatabaseError("Saved expense could not be loaded.")
        return created

    def get_by_id(self, expense_id: int) -> Optional[Expense]:
        conn = self.db.connect()
        row = conn.execute(
            f"{_BASE_SELECT} WHERE e.id = ?",
            (expense_id,),
        ).fetchone()
        return self._row_to_expense(row) if row else None

    def update(
        self,
        expense_id: int,
        amount_paise: int,
        category_id: int,
        description: str,
        transaction_date: str,
        payment_method: str = "",
    ) -> Expense:
        """Update an existing expense record and return the updated `Expense`."""
        now = utc_now_iso()
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    """
                    UPDATE expenses
                    SET amount_paise = ?,
                        category_id = ?,
                        description = ?,
                        transaction_date = ?,
                        payment_method = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        amount_paise,
                        category_id,
                        description,
                        transaction_date,
                        payment_method,
                        now,
                        expense_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Expense not found.")
        except sqlite3.IntegrityError as exc:
            raise ValueError("Invalid expense amount or category.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed to update expense id=%s", expense_id)
            raise DatabaseError("Could not update expense.") from exc

        updated = self.get_by_id(expense_id)
        if updated is None:
            raise DatabaseError("Updated expense could not be loaded.")
        return updated

    def delete(self, expense_id: int) -> None:
        """Delete an expense by ID."""
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    "DELETE FROM expenses WHERE id = ?",
                    (expense_id,),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Expense not found.")
        except sqlite3.Error as exc:
            logger.exception("Failed to delete expense id=%s", expense_id)
            raise DatabaseError("Could not delete expense.") from exc

    def list_filtered(
        self,
        search: str = "",
        category_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        sort: str = "date_desc",
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Expense]:
        """Query expenses using parameterized WHERE clauses and safe sort mapping."""
        clauses: list[str] = []
        params: list[object] = []

        if search:
            clauses.append("(e.description LIKE ? OR c.name LIKE ?)")
            pattern = f"%{search}%"
            params.extend([pattern, pattern])
        if category_id is not None:
            clauses.append("e.category_id = ?")
            params.append(category_id)
        if start_date:
            clauses.append("e.transaction_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("e.transaction_date <= ?")
            params.append(end_date)

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        # Whitelist sort expressions so user input is never interpolated into SQL.
        order_map = {
            "date_desc": "e.transaction_date DESC, e.id DESC",
            "date_asc": "e.transaction_date ASC, e.id ASC",
            "amount_desc": "e.amount_paise DESC, e.id DESC",
            "amount_asc": "e.amount_paise ASC, e.id ASC",
        }
        order_sql = order_map.get(sort, order_map["date_desc"])

        sql = f"{_BASE_SELECT}{where_sql} ORDER BY {order_sql}"
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        conn = self.db.connect()
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_expense(row) for row in rows]

    def sum_paise(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        category_id: Optional[int] = None,
    ) -> int:
        """Return exact integer sum of expense paise matching the filters."""
        clauses: list[str] = []
        params: list[object] = []

        if start_date:
            clauses.append("transaction_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("transaction_date <= ?")
            params.append(end_date)
        if category_id is not None:
            clauses.append("category_id = ?")
            params.append(category_id)

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        conn = self.db.connect()
        row = conn.execute(
            f"SELECT COALESCE(SUM(amount_paise), 0) AS total FROM expenses{where_sql}",
            tuple(params),
        ).fetchone()
        return int(row["total"]) if row else 0

    def category_totals(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict[str, object]]:
        """Return per-category exact paise totals ordered highest first."""
        clauses: list[str] = []
        params: list[object] = []

        if start_date:
            clauses.append("e.transaction_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("e.transaction_date <= ?")
            params.append(end_date)

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        conn = self.db.connect()
        rows = conn.execute(
            f"""
            SELECT
                c.id AS category_id,
                c.name AS category_name,
                c.icon AS category_icon,
                c.color AS category_color,
                SUM(e.amount_paise) AS total_paise,
                COUNT(e.id) AS tx_count
            FROM expenses e
            INNER JOIN expense_categories c ON c.id = e.category_id
            {where_sql}
            GROUP BY c.id, c.name, c.icon, c.color
            ORDER BY total_paise DESC, c.name COLLATE NOCASE ASC
            """,
            tuple(params),
        ).fetchall()
        return [
            {
                "category_id": int(row["category_id"]),
                "category_name": str(row["category_name"]),
                "category_icon": str(row["category_icon"]),
                "category_color": str(row["category_color"]),
                "total_paise": int(row["total_paise"]),
                "count": int(row["tx_count"]),
            }
            for row in rows
        ]

    def monthly_totals(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, int]:
        """Return mapping of `YYYY-MM` -> exact expense total in paise."""
        clauses: list[str] = []
        params: list[object] = []
        if start_date:
            clauses.append("transaction_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("transaction_date <= ?")
            params.append(end_date)

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        conn = self.db.connect()
        rows = conn.execute(
            f"""
            SELECT substr(transaction_date, 1, 7) AS ym, SUM(amount_paise) AS total_paise
            FROM expenses
            {where_sql}
            GROUP BY ym
            ORDER BY ym ASC
            """,
            tuple(params),
        ).fetchall()
        return {str(row["ym"]): int(row["total_paise"]) for row in rows}
