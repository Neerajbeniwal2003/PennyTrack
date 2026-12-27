"""Tests for monthly budgets, duplicate prevention, spending math, and thresholds."""

from pathlib import Path
import tempfile
import unittest

from database import DatabaseManager
from repositories import BudgetRepository, CategoryRepository, ExpenseRepository
from services import BudgetService, ExpenseService


class TestBudgetService(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(Path(self.tmpdir.name) / "budgets.db")
        self.db.initialize()
        self.cat_repo = CategoryRepository(self.db)
        self.exp_repo = ExpenseRepository(self.db)
        self.bud_repo = BudgetRepository(self.db)
        self.expense_service = ExpenseService(self.exp_repo, self.cat_repo)
        self.budget_service = BudgetService(self.bud_repo, self.exp_repo, self.cat_repo)
        self.food = self.cat_repo.get_expense_category_by_name("Food")

    def tearDown(self) -> None:
        self.db.close()
        self.tmpdir.cleanup()

    def test_budget_crud_and_duplicate_rejection(self) -> None:
        total = self.budget_service.create_budget(12, 2026, "10000.00", category_id=None)
        food_b = self.budget_service.create_budget(12, 2026, "2000.00", category_id=self.food.id)
        self.assertEqual(total.amount_paise, 1000000)
        self.assertEqual(food_b.amount_paise, 200000)

        with self.assertRaises(ValueError):
            self.budget_service.create_budget(12, 2026, "12000.00", category_id=None)
        with self.assertRaises(ValueError):
            self.budget_service.create_budget(12, 2026, "2500.00", category_id=self.food.id)

        updated = self.budget_service.update_budget(food_b.id, "2500.00")
        self.assertEqual(updated.amount_paise, 250000)

        self.budget_service.delete_budget(food_b.id)
        remaining = self.budget_service.list_progress_for_month(12, 2026)
        self.assertEqual(len(remaining), 1)

    def test_budget_progress_and_warning_thresholds(self) -> None:
        self.budget_service.create_budget(12, 2026, "1000.00", category_id=self.food.id)
        # Other month expense must NOT count toward Dec 2026.
        self.expense_service.add_expense("500.00", self.food.id, "Nov meal", "2026-11-30")

        # 79.99% -> ok (does not prematurely trigger 80% warning)
        self.expense_service.add_expense("799.90", self.food.id, "Meal 1", "2026-12-05")
        p = self.budget_service.list_progress_for_month(12, 2026)[0]
        self.assertEqual(p.spent_paise, 79990)
        self.assertEqual(p.remaining_paise, 20010)
        self.assertEqual(p.percent_used, 79)
        self.assertEqual(p.status, "ok")

        # Add 0.10 -> 80.00% -> warning
        self.expense_service.add_expense("0.10", self.food.id, "Snack", "2026-12-06")
        p = self.budget_service.list_progress_for_month(12, 2026)[0]
        self.assertEqual(p.percent_used, 80)
        self.assertEqual(p.status, "warning")

        # Add 250.00 -> 105.00% -> exceeded
        self.expense_service.add_expense("250.00", self.food.id, "Dinner", "2026-12-07")
        p = self.budget_service.list_progress_for_month(12, 2026)[0]
        self.assertEqual(p.spent_paise, 105000)
        self.assertEqual(p.remaining_paise, -5000)
        self.assertEqual(p.percent_used, 105)
        self.assertEqual(p.status, "exceeded")


if __name__ == "__main__":
    unittest.main()
