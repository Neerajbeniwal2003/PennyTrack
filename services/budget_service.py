"""Business logic for monthly budgets and exact integer progress tracking."""

import calendar
from typing import Optional

from constants import DEFAULT_BUDGET_LIMIT_PERCENT, DEFAULT_BUDGET_WARNING_PERCENT
from models.budget import Budget, BudgetProgress
from repositories.budget_repository import BudgetRepository
from repositories.category_repository import CategoryRepository
from repositories.expense_repository import ExpenseRepository
from validation import validate_amount_text, validate_month_year


def _month_range(month: int, year: int) -> tuple[str, str]:
    last_day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last_day:02d}"


class BudgetService:
    """Manages monthly total and category budgets without touching float math."""

    def __init__(
        self,
        budget_repo: BudgetRepository,
        expense_repo: ExpenseRepository,
        category_repo: CategoryRepository,
    ) -> None:
        self.budget_repo = budget_repo
        self.expense_repo = expense_repo
        self.category_repo = category_repo

    def create_budget(
        self,
        month: int,
        year: int,
        amount_raw: Optional[str],
        category_id: Optional[int] = None,
    ) -> Budget:
        date_error = validate_month_year(month, year)
        if date_error:
            raise ValueError(date_error)

        amount_paise, amount_error = validate_amount_text(amount_raw)
        if amount_error or amount_paise is None:
            raise ValueError(amount_error or "Please enter a valid budget amount.")

        if category_id is not None:
            category = self.category_repo.get_expense_category_by_id(category_id)
            if category is None:
                raise ValueError("Selected category does not exist.")

        return self.budget_repo.create(
            month=month,
            year=year,
            amount_paise=amount_paise,
            category_id=category_id,
        )

    def update_budget(self, budget_id: int, amount_raw: Optional[str]) -> Budget:
        amount_paise, amount_error = validate_amount_text(amount_raw)
        if amount_error or amount_paise is None:
            raise ValueError(amount_error or "Please enter a valid budget amount.")
        return self.budget_repo.update(budget_id=budget_id, amount_paise=amount_paise)

    def delete_budget(self, budget_id: int) -> None:
        self.budget_repo.delete(budget_id)

    def list_progress_for_month(
        self,
        month: int,
        year: int,
        warning_percent: int = DEFAULT_BUDGET_WARNING_PERCENT,
        limit_percent: int = DEFAULT_BUDGET_LIMIT_PERCENT,
    ) -> list[BudgetProgress]:
        """Compute exact spent, remaining, integer percentage, and warning state."""
        start_date, end_date = _month_range(month, year)
        budgets = self.budget_repo.list_for_month(month, year)
        progress_list: list[BudgetProgress] = []

        for budget in budgets:
            spent_paise = self.expense_repo.sum_paise(
                start_date=start_date,
                end_date=end_date,
                category_id=budget.category_id,
            )
            remaining_paise = budget.amount_paise - spent_paise
            # Integer percentage using floor rounding (no float math).
            percent_used = (spent_paise * 100) // budget.amount_paise

            # Cross-multiply against thresholds so e.g. 79.9% doesn't trigger 80%.
            if spent_paise * 100 >= budget.amount_paise * limit_percent:
                status = "exceeded"
            elif spent_paise * 100 >= budget.amount_paise * warning_percent:
                status = "warning"
            else:
                status = "ok"

            progress_list.append(
                BudgetProgress(
                    budget=budget,
                    spent_paise=spent_paise,
                    remaining_paise=remaining_paise,
                    percent_used=percent_used,
                    status=status,
                )
            )
        return progress_list

    def get_total_budget_progress(
        self,
        month: int,
        year: int,
        warning_percent: int = DEFAULT_BUDGET_WARNING_PERCENT,
        limit_percent: int = DEFAULT_BUDGET_LIMIT_PERCENT,
    ) -> Optional[BudgetProgress]:
        """Return progress for the month's overall budget, or None if not set."""
        for item in self.list_progress_for_month(
            month=month,
            year=year,
            warning_percent=warning_percent,
            limit_percent=limit_percent,
        ):
            if item.budget.category_id is None:
                return item
        return None
