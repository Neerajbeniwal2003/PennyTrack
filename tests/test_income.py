"""Tests for income CRUD, validation, and balance separation from expenses."""

from pathlib import Path
import tempfile
import unittest

from database import DatabaseManager
from repositories import BudgetRepository, CategoryRepository, ExpenseRepository, IncomeRepository
from services import AnalyticsService, ExpenseService, IncomeService


class TestIncomeService(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(Path(self.tmpdir.name) / "income.db")
        self.db.initialize()
        self.cat_repo = CategoryRepository(self.db)
        self.exp_repo = ExpenseRepository(self.db)
        self.inc_repo = IncomeRepository(self.db)
        self.bud_repo = BudgetRepository(self.db)
        self.expense_service = ExpenseService(self.exp_repo, self.cat_repo)
        self.income_service = IncomeService(self.inc_repo, self.cat_repo)
        self.analytics = AnalyticsService(self.exp_repo, self.inc_repo, self.bud_repo)
        self.salary = self.income_service.list_sources()[0]
        self.food = self.cat_repo.get_expense_category_by_name("Food")

    def tearDown(self) -> None:
        self.db.close()
        self.tmpdir.cleanup()

    def test_income_crud_and_exact_totals(self) -> None:
        i1 = self.income_service.add_income("50000.50", self.salary.id, "Dec pay", "2026-12-01")
        i2 = self.income_service.add_income("1200.25", self.salary.id, "Bonus", "2026-12-05")
        self.assertEqual(i1.amount_paise, 5000050)
        self.assertEqual(self.income_service.total_paise(), 5120075)

        self.income_service.update_income(i2.id, "1500.00", self.salary.id, "Updated bonus", "2026-12-05")
        self.assertEqual(self.income_service.total_paise(), 5150050)

        self.income_service.delete_income(i2.id)
        self.assertEqual(self.income_service.total_paise(), 5000050)

    def test_balance_separates_income_and_expenses(self) -> None:
        self.income_service.add_income("1000.00", self.salary.id, "Pay", "2026-12-01")
        self.expense_service.add_expense("199.99", self.food.id, "Groceries", "2026-12-02")

        summary = self.analytics.get_dashboard_summary(selected_year=2026, selected_month=12)
        self.assertEqual(summary.total_income_paise, 100000)
        self.assertEqual(summary.total_expense_paise, 19999)
        self.assertEqual(summary.balance_paise, 80001)

    def test_rejects_invalid_income(self) -> None:
        with self.assertRaises(ValueError):
            self.income_service.add_income("0", self.salary.id, "Zero", "2026-12-01")
        with self.assertRaises(ValueError):
            self.income_service.add_income("100.555", self.salary.id, "Bad", "2026-12-01")
        with self.assertRaises(ValueError):
            self.income_service.add_income("100", None, "No source", "2026-12-01")


if __name__ == "__main__":
    unittest.main()
