"""Tests for expense CRUD, category management, validation, and exact paise totals."""

from pathlib import Path
import tempfile
import unittest

from database import DatabaseManager
from repositories import CategoryRepository, ExpenseRepository
from services import ExpenseService


class TestExpenseService(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(Path(self.tmpdir.name) / "expenses.db")
        self.db.initialize()
        self.cat_repo = CategoryRepository(self.db)
        self.exp_repo = ExpenseRepository(self.db)
        self.service = ExpenseService(self.exp_repo, self.cat_repo)
        self.food = self.cat_repo.get_expense_category_by_name("Food")
        self.travel = self.cat_repo.get_expense_category_by_name("Travel")

    def tearDown(self) -> None:
        self.db.close()
        self.tmpdir.cleanup()

    def test_expense_crud_and_exact_totals(self) -> None:
        e1 = self.service.add_expense("19.99", self.food.id, "Coffee", "2026-12-01", "UPI")
        e2 = self.service.add_expense("0.10", self.food.id, "Small item", "2026-12-02", "Cash")
        e3 = self.service.add_expense("0.20", self.travel.id, "Bus", "2026-12-03", "")

        self.assertEqual(e1.amount_paise, 1999)
        self.assertEqual(self.service.total_paise(), 2029)

        updated = self.service.update_expense(
            e1.id, "25.00", self.food.id, "Lunch", "2026-12-01", "Debit Card"
        )
        self.assertEqual(updated.amount_paise, 2500)
        self.assertEqual(updated.description, "Lunch")
        self.assertEqual(self.service.total_paise(), 2530)

        self.service.delete_expense(e2.id)
        self.assertIsNone(self.service.get_expense(e2.id))
        self.assertEqual(self.service.total_paise(), 2520)

        # Verify filtering and search.
        travel_items = self.service.list_expenses(category_id=self.travel.id)
        self.assertEqual(len(travel_items), 1)
        self.assertEqual(travel_items[0].id, e3.id)

        searched = self.service.list_expenses(search="Lunch")
        self.assertEqual(len(searched), 1)
        self.assertEqual(searched[0].id, e1.id)

    def test_rejects_invalid_expenses_without_writing(self) -> None:
        bad_cases = [
            ("", self.food.id, "2026-12-01"),
            ("10.500", self.food.id, "2026-12-01"),
            ("nan", self.food.id, "2026-12-01"),
            ("inf", self.food.id, "2026-12-01"),
            ("0", self.food.id, "2026-12-01"),
            ("-5", self.food.id, "2026-12-01"),
            ("10", None, "2026-12-01"),
            ("10", 99999, "2026-12-01"),
            ("10", self.food.id, "not-a-date"),
        ]
        for amount, cat_id, tx_date in bad_cases:
            with self.subTest(amount=amount, cat_id=cat_id, tx_date=tx_date):
                with self.assertRaises(ValueError):
                    self.service.add_expense(amount, cat_id, "Desc", tx_date)
        self.assertEqual(self.service.total_paise(), 0)

    def test_custom_category_crud_and_delete_protection(self) -> None:
        custom = self.service.create_category("Subscriptions", "credit_card", "#7C3AED")
        self.assertFalse(custom.is_default)

        self.service.add_expense("199.00", custom.id, "Cloud", "2026-12-01")
        with self.assertRaises(ValueError):
            self.service.delete_category(custom.id)

        empty_cat = self.service.create_category("Hobbies", "category", "#16A34A")
        self.service.delete_category(empty_cat.id)
        names = [c.name for c in self.service.list_categories()]
        self.assertNotIn("Hobbies", names)


if __name__ == "__main__":
    unittest.main()
