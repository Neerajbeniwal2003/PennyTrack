"""Tests for CSV export formatting and backup/restore safety."""

import csv
import io
from pathlib import Path
import tempfile
import unittest

from database import DatabaseManager
from repositories import BudgetRepository, CategoryRepository, ExpenseRepository, IncomeRepository
from services import AnalyticsService, ExpenseService, ExportService, IncomeService


class TestExportService(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(Path(self.tmpdir.name) / "export.db")
        self.db.initialize()
        self.cat_repo = CategoryRepository(self.db)
        self.exp_repo = ExpenseRepository(self.db)
        self.inc_repo = IncomeRepository(self.db)
        self.bud_repo = BudgetRepository(self.db)
        self.expenses = ExpenseService(self.exp_repo, self.cat_repo)
        self.income = IncomeService(self.inc_repo, self.cat_repo)
        self.analytics = AnalyticsService(self.exp_repo, self.inc_repo, self.bud_repo)
        self.exporter = ExportService(self.db, self.analytics)
        self.food = self.cat_repo.get_expense_category_by_name("Food")
        self.salary = self.income.list_sources()[0]

    def tearDown(self) -> None:
        self.db.close()
        self.tmpdir.cleanup()

    def test_csv_export_preserves_exact_rupee_values(self) -> None:
        self.income.add_income("10000.05", self.salary.id, "Paycheck", "2026-12-01")
        self.expenses.add_expense("19.99", self.food.id, "Coffee", "2026-12-02", "UPI")

        csv_path, count = self.exporter.export_transactions_csv(
            destination=Path(self.tmpdir.name) / "out.csv"
        )
        self.assertEqual(count, 2)
        text = csv_path.read_text(encoding="utf-8-sig")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            ["ID", "Type", "Amount", "Category/Source", "Description", "Date", "Payment Method"],
        )
        self.assertEqual(rows[1][1], "Income")
        self.assertEqual(rows[1][2], "10000.05")
        self.assertEqual(rows[2][1], "Expense")
        self.assertEqual(rows[2][2], "19.99")
        self.assertEqual(rows[2][6], "UPI")

    def test_backup_creation(self) -> None:
        self.expenses.add_expense("50.00", self.food.id, "Tea", "2026-12-02")
        backup_path = self.exporter.create_backup()
        self.assertTrue(backup_path.exists())
        self.exporter.validate_backup(backup_path)


if __name__ == "__main__":
    unittest.main()
