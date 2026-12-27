"""Tests for analytics calculations, date boundaries, trends, and empty datasets."""

from datetime import date
from pathlib import Path
import tempfile
import unittest

from database import DatabaseManager
from repositories import BudgetRepository, CategoryRepository, ExpenseRepository, IncomeRepository
from services import AnalyticsService, BudgetService, ExpenseService, IncomeService, preset_date_range


class TestAnalyticsService(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(Path(self.tmpdir.name) / "analytics.db")
        self.db.initialize()
        self.cat_repo = CategoryRepository(self.db)
        self.exp_repo = ExpenseRepository(self.db)
        self.inc_repo = IncomeRepository(self.db)
        self.bud_repo = BudgetRepository(self.db)
        self.expenses = ExpenseService(self.exp_repo, self.cat_repo)
        self.income = IncomeService(self.inc_repo, self.cat_repo)
        self.budgets = BudgetService(self.bud_repo, self.exp_repo, self.cat_repo)
        self.analytics = AnalyticsService(self.exp_repo, self.inc_repo, self.bud_repo)
        self.food = self.cat_repo.get_expense_category_by_name("Food")
        self.bills = self.cat_repo.get_expense_category_by_name("Bills")
        self.salary = self.income.list_sources()[0]

    def tearDown(self) -> None:
        self.db.close()
        self.tmpdir.cleanup()

    def test_empty_dataset_returns_zeros(self) -> None:
        summary = self.analytics.get_dashboard_summary(
            selected_year=2026, selected_month=12, today=date(2026, 12, 15)
        )
        self.assertEqual(summary.total_income_paise, 0)
        self.assertEqual(summary.total_expense_paise, 0)
        self.assertEqual(summary.balance_paise, 0)
        self.assertIsNone(summary.monthly_budget_paise)
        self.assertEqual(summary.category_breakdown, [])
        self.assertEqual(summary.recent_transactions, [])

        report = self.analytics.get_analytics_report("2026-12-01", "2026-12-31")
        self.assertEqual(report.total_expense_paise, 0)
        self.assertEqual(report.average_daily_expense_paise, 0)

    def test_dashboard_time_windows_and_report(self) -> None:
        self.income.add_income("10000.00", self.salary.id, "Salary", "2026-12-01")
        self.expenses.add_expense("300.00", self.food.id, "Today meal", "2026-12-16")
        self.expenses.add_expense("200.00", self.food.id, "Earlier this week", "2026-12-14")  # Mon
        self.expenses.add_expense("500.00", self.bills.id, "Electric", "2026-12-02")
        self.expenses.add_expense("400.00", self.bills.id, "Nov bill", "2026-11-20")
        self.budgets.create_budget(12, 2026, "2000.00", category_id=None)

        summary = self.analytics.get_dashboard_summary(
            selected_year=2026, selected_month=12, today=date(2026, 12, 16)
        )
        self.assertEqual(summary.today_expense_paise, 30000)
        self.assertEqual(summary.week_expense_paise, 50000)
        self.assertEqual(summary.month_expense_paise, 100000)
        self.assertEqual(summary.total_expense_paise, 140000)
        self.assertEqual(summary.balance_paise, 860000)
        self.assertEqual(summary.remaining_budget_paise, 100000)

        # Report over 10 days (2026-12-01 to 2026-12-10): only 500.00 bill falls inside.
        report = self.analytics.get_analytics_report("2026-12-01", "2026-12-10")
        self.assertEqual(report.days_in_period, 10)
        self.assertEqual(report.total_expense_paise, 50000)
        self.assertEqual(report.average_daily_expense_paise, 5000)
        self.assertEqual(report.category_breakdown[0].category_name, "Bills")

    def test_preset_date_ranges(self) -> None:
        self.assertEqual(
            preset_date_range("this_month", today=date(2026, 12, 20)),
            ("2026-12-01", "2026-12-31"),
        )
        self.assertEqual(
            preset_date_range("previous_month", today=date(2026, 1, 10)),
            ("2025-12-01", "2025-12-31"),
        )
        self.assertEqual(
            preset_date_range("last_3_months", today=date(2026, 12, 10)),
            ("2026-10-01", "2026-12-31"),
        )

    def test_invalid_range_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.analytics.get_analytics_report("2026-12-20", "2026-12-01")


if __name__ == "__main__":
    unittest.main()
