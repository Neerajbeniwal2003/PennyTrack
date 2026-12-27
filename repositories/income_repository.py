"""Database operations for income records."""

import sqlite3
from typing import Optional

from database import DatabaseError, DatabaseManager, utc_now_iso
from logging_config import get_logger
from models.income import Income

logger = get_logger("repositories.income")

_BASE_SELECT = """
    SELECT
        i.id,
        i.amount_paise,
        i.source_id,
        s.name AS source_name,
        i.description,
        i.transaction_date,
        i.created_at,
        i.updated_at
    FROM income i
    INNER JOIN income_sources s ON s.id = i.source_id
"""


class IncomeRepository:
    """Parameterized CRUD and aggregate queries for the `income` table."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    @staticmethod
    def _row_to_income(row: sqlite3.Row) -> Income:
        return Income(
            id=int(row["id"]),
            amount_paise=int(row["amount_paise"]),
            source_id=int(row["source_id"]),
            source_name=str(row["source_name"]),
            description=str(row["description"]),
            transaction_date=str(row["transaction_date"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def create(
        self,
        amount_paise: int,
        source_id: int,
        description: str,
        transaction_date: str,
    ) -> Income:
        """Insert a new income record and return the saved `Income`."""
        now = utc_now_iso()
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    """
                    INSERT INTO income (
                        amount_paise, source_id, description,
                        transaction_date, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        amount_paise,
                        source_id,
                        description,
                        transaction_date,
                        now,
                        now,
                    ),
                )
                income_id = int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            logger.warning("Income insert rejected by constraint: %s", exc)
            raise ValueError("Invalid income amount or source.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed to insert income")
            raise DatabaseError("Could not save income.") from exc

        created = self.get_by_id(income_id)
        if created is None:
            raise DatabaseError("Saved income could not be loaded.")
        return created

    def get_by_id(self, income_id: int) -> Optional[Income]:
        conn = self.db.connect()
        row = conn.execute(
            f"{_BASE_SELECT} WHERE i.id = ?",
            (income_id,),
        ).fetchone()
        return self._row_to_income(row) if row else None

    def update(
        self,
        income_id: int,
        amount_paise: int,
        source_id: int,
        description: str,
        transaction_date: str,
    ) -> Income:
        """Update an existing income record."""
        now = utc_now_iso()
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    """
                    UPDATE income
                    SET amount_paise = ?,
                        source_id = ?,
                        description = ?,
                        transaction_date = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        amount_paise,
                        source_id,
                        description,
                        transaction_date,
                        now,
                        income_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Income entry not found.")
        except sqlite3.IntegrityError as exc:
            raise ValueError("Invalid income amount or source.") from exc
        except sqlite3.Error as exc:
            logger.exception("Failed to update income id=%s", income_id)
            raise DatabaseError("Could not update income.") from exc

        updated = self.get_by_id(income_id)
        if updated is None:
            raise DatabaseError("Updated income could not be loaded.")
        return updated

    def delete(self, income_id: int) -> None:
        try:
            with self.db.transaction() as tx:
                cursor = tx.execute(
                    "DELETE FROM income WHERE id = ?",
                    (income_id,),
                )
                if cursor.rowcount == 0:
                    raise ValueError("Income entry not found.")
        except sqlite3.Error as exc:
            logger.exception("Failed to delete income id=%s", income_id)
            raise DatabaseError("Could not delete income.") from exc

    def list_filtered(
        self,
        search: str = "",
        source_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        sort: str = "date_desc",
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Income]:
        clauses: list[str] = []
        params: list[object] = []

        if search:
            clauses.append("(i.description LIKE ? OR s.name LIKE ?)")
            pattern = f"%{search}%"
            params.extend([pattern, pattern])
        if source_id is not None:
            clauses.append("i.source_id = ?")
            params.append(source_id)
        if start_date:
            clauses.append("i.transaction_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("i.transaction_date <= ?")
            params.append(end_date)

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        order_map = {
            "date_desc": "i.transaction_date DESC, i.id DESC",
            "date_asc": "i.transaction_date ASC, i.id ASC",
            "amount_desc": "i.amount_paise DESC, i.id DESC",
            "amount_asc": "i.amount_paise ASC, i.id ASC",
        }
        order_sql = order_map.get(sort, order_map["date_desc"])

        sql = f"{_BASE_SELECT}{where_sql} ORDER BY {order_sql}"
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        conn = self.db.connect()
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_income(row) for row in rows]

    def sum_paise(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> int:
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
        row = conn.execute(
            f"SELECT COALESCE(SUM(amount_paise), 0) AS total FROM income{where_sql}",
            tuple(params),
        ).fetchone()
        return int(row["total"]) if row else 0

    def monthly_totals(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, int]:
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
            FROM income
            {where_sql}
            GROUP BY ym
            ORDER BY ym ASC
            """,
            tuple(params),
        ).fetchall()
        return {str(row["ym"]): int(row["total_paise"]) for row in rows}
