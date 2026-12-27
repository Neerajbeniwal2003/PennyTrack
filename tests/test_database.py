"""Tests for SQLite initialization, constraints, foreign keys, persistence, and backup."""

from pathlib import Path
import sqlite3
import tempfile
import unittest

from database import CURRENT_SCHEMA_VERSION, DatabaseError, DatabaseManager


class TestDatabaseManager(unittest.TestCase):
    """Exercise database integrity using isolated temporary directories."""

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"
        self.db = DatabaseManager(self.db_path)
        self.db.initialize()

    def tearDown(self) -> None:
        self.db.close()
        self.tmpdir.cleanup()

    def test_initializes_schema_and_seeds_defaults(self) -> None:
        conn = self.db.connect()
        version = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
        self.assertEqual(version, CURRENT_SCHEMA_VERSION)

        cat_count = conn.execute("SELECT COUNT(*) FROM expense_categories").fetchone()[0]
        src_count = conn.execute("SELECT COUNT(*) FROM income_sources").fetchone()[0]
        self.assertGreaterEqual(cat_count, 10)
        self.assertGreaterEqual(src_count, 6)

    def test_enforces_positive_amount_check_constraint(self) -> None:
        conn = self.db.connect()
        cat_id = conn.execute("SELECT id FROM expense_categories LIMIT 1").fetchone()[0]
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO expenses (
                    amount_paise, category_id, description, transaction_date,
                    payment_method, created_at, updated_at
                )
                VALUES (0, ?, 'Invalid', '2026-12-01', '', '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')
                """,
                (cat_id,),
            )

    def test_enforces_foreign_keys(self) -> None:
        conn = self.db.connect()
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO expenses (
                    amount_paise, category_id, description, transaction_date,
                    payment_method, created_at, updated_at
                )
                VALUES (1000, 99999, 'Bad FK', '2026-12-01', '', '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')
                """
            )

    def test_prevents_duplicate_total_and_category_budgets(self) -> None:
        conn = self.db.connect()
        cat_id = conn.execute("SELECT id FROM expense_categories LIMIT 1").fetchone()[0]
        # Total monthly budget (NULL category_id) cannot be duplicated!
        conn.execute(
            """
            INSERT INTO budgets (month, year, category_id, amount_paise, created_at, updated_at)
            VALUES (12, 2026, NULL, 500000, '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')
            """
        )
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO budgets (month, year, category_id, amount_paise, created_at, updated_at)
                VALUES (12, 2026, NULL, 600000, '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')
                """
            )
        # Category budget cannot be duplicated for the same month/year.
        conn.execute(
            """
            INSERT INTO budgets (month, year, category_id, amount_paise, created_at, updated_at)
            VALUES (12, 2026, ?, 200000, '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')
            """,
            (cat_id,),
        )
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO budgets (month, year, category_id, amount_paise, created_at, updated_at)
                VALUES (12, 2026, ?, 300000, '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')
                """,
                (cat_id,),
            )

    def test_transaction_rollback_on_error(self) -> None:
        conn = self.db.connect()
        cat_id = conn.execute("SELECT id FROM expense_categories LIMIT 1").fetchone()[0]
        with self.assertRaises(RuntimeError):
            with self.db.transaction() as tx:
                tx.execute(
                    """
                    INSERT INTO expenses (
                        amount_paise, category_id, description, transaction_date,
                        payment_method, created_at, updated_at
                    )
                    VALUES (5000, ?, 'Should rollback', '2026-12-01', '', '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')
                    """,
                    (cat_id,),
                )
                raise RuntimeError("Simulated crash")
        count = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
        self.assertEqual(count, 0)

    def test_data_persists_across_reopen(self) -> None:
        conn = self.db.connect()
        cat_id = conn.execute("SELECT id FROM expense_categories LIMIT 1").fetchone()[0]
        with self.db.transaction() as tx:
            tx.execute(
                """
                INSERT INTO expenses (
                    amount_paise, category_id, description, transaction_date,
                    payment_method, created_at, updated_at
                )
                VALUES (1999, ?, 'Coffee', '2026-12-10', 'UPI', '2026-12-10T00:00:00+00:00', '2026-12-10T00:00:00+00:00')
                """,
                (cat_id,),
            )
        self.db.close()

        reopened = DatabaseManager(self.db_path)
        reopened.initialize()
        row = reopened.connect().execute("SELECT amount_paise, description FROM expenses").fetchone()
        reopened.close()
        self.assertEqual(row["amount_paise"], 1999)
        self.assertEqual(row["description"], "Coffee")

    def test_backup_validate_and_restore(self) -> None:
        conn = self.db.connect()
        cat_id = conn.execute("SELECT id FROM expense_categories LIMIT 1").fetchone()[0]
        with self.db.transaction() as tx:
            tx.execute(
                """
                INSERT INTO expenses (
                    amount_paise, category_id, description, transaction_date,
                    payment_method, created_at, updated_at
                )
                VALUES (45075, ?, 'Original', '2026-12-01', '', '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')
                """,
                (cat_id,),
            )
        backup_path = Path(self.tmpdir.name) / "backup.db"
        self.db.backup_to(backup_path)
        self.db.validate_backup_file(backup_path)

        # Modify live DB, then restore from backup.
        with self.db.transaction() as tx:
            tx.execute("DELETE FROM expenses")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0], 0)

        safety_backup = self.db.restore_from(backup_path)
        self.assertIsNotNone(safety_backup)
        self.assertTrue(safety_backup.exists())
        row = conn.execute("SELECT amount_paise, description FROM expenses").fetchone()
        self.assertEqual(row["amount_paise"], 45075)
        self.assertEqual(row["description"], "Original")

    def test_rejects_corrupt_backup_file(self) -> None:
        bad_file = Path(self.tmpdir.name) / "not_a_db.db"
        bad_file.write_bytes(b"definitely not sqlite" * 20)
        with self.assertRaises(DatabaseError):
            self.db.validate_backup_file(bad_file)


if __name__ == "__main__":
    unittest.main()
