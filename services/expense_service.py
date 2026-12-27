"""Business logic for managing expenses and expense categories."""

from typing import Optional

from constants import PAYMENT_METHODS
from models.category import ExpenseCategory
from models.expense import Expense
from repositories.category_repository import CategoryRepository
from repositories.expense_repository import ExpenseRepository
from validation import (
    validate_amount_text,
    validate_category_name,
    validate_description,
    validate_iso_date,
)


class ExpenseService:
    """Validates expense operations before delegating to SQLite repositories."""

    def __init__(
        self,
        expense_repo: ExpenseRepository,
        category_repo: CategoryRepository,
    ) -> None:
        self.expense_repo = expense_repo
        self.category_repo = category_repo

    # ------------------------------------------------------------------
    # Expense categories
    # ------------------------------------------------------------------

    def list_categories(self) -> list[ExpenseCategory]:
        return self.category_repo.list_expense_categories()

    def create_category(
        self, name_raw: str, icon: str = "category", color: str = "#2563EB"
    ) -> ExpenseCategory:
        name, error = validate_category_name(name_raw)
        if error:
            raise ValueError(error)
        return self.category_repo.create_expense_category(
            name=name,
            icon=icon or "category",
            color=color or "#2563EB",
        )

    def update_category(
        self, category_id: int, name_raw: str, icon: str, color: str
    ) -> ExpenseCategory:
        name, error = validate_category_name(name_raw)
        if error:
            raise ValueError(error)
        return self.category_repo.update_expense_category(
            category_id=category_id,
            name=name,
            icon=icon or "category",
            color=color or "#2563EB",
        )

    def delete_category(self, category_id: int) -> None:
        count = self.category_repo.count_expenses_for_category(category_id)
        if count > 0:
            raise ValueError(
                f"Cannot delete this category because {count} expense(s) use it."
            )
        self.category_repo.delete_expense_category(category_id)

    # ------------------------------------------------------------------
    # Expense CRUD
    # ------------------------------------------------------------------

    def _validate_fields(
        self,
        amount_raw: Optional[str],
        category_id: Optional[int],
        description_raw: Optional[str],
        date_raw: Optional[str],
        payment_method: Optional[str],
    ) -> tuple[int, int, str, str, str]:
        amount_paise, amount_error = validate_amount_text(amount_raw)
        if amount_error or amount_paise is None:
            raise ValueError(amount_error or "Please enter a valid amount.")

        if category_id is None:
            raise ValueError("Please select a category.")
        category = self.category_repo.get_expense_category_by_id(category_id)
        if category is None:
            raise ValueError("The selected category does not exist.")

        description, desc_error = validate_description(description_raw)
        if desc_error:
            raise ValueError(desc_error)

        iso_date, date_error = validate_iso_date(date_raw)
        if date_error or iso_date is None:
            raise ValueError(date_error or "Please select a valid date.")

        cleaned_payment = (payment_method or "").strip()
        if cleaned_payment and cleaned_payment not in PAYMENT_METHODS:
            raise ValueError("Please choose a valid payment method.")

        return amount_paise, category_id, description, iso_date, cleaned_payment

    def add_expense(
        self,
        amount_raw: Optional[str],
        category_id: Optional[int],
        description_raw: Optional[str],
        transaction_date: Optional[str],
        payment_method: Optional[str] = "",
    ) -> Expense:
        """Validate and persist a new expense in integer paise."""
        amount_paise, valid_cat_id, description, iso_date, method = (
            self._validate_fields(
                amount_raw=amount_raw,
                category_id=category_id,
                description_raw=description_raw,
                date_raw=transaction_date,
                payment_method=payment_method,
            )
        )
        return self.expense_repo.create(
            amount_paise=amount_paise,
            category_id=valid_cat_id,
            description=description,
            transaction_date=iso_date,
            payment_method=method,
        )

    def update_expense(
        self,
        expense_id: int,
        amount_raw: Optional[str],
        category_id: Optional[int],
        description_raw: Optional[str],
        transaction_date: Optional[str],
        payment_method: Optional[str] = "",
    ) -> Expense:
        """Validate and update an existing expense."""
        amount_paise, valid_cat_id, description, iso_date, method = (
            self._validate_fields(
                amount_raw=amount_raw,
                category_id=category_id,
                description_raw=description_raw,
                date_raw=transaction_date,
                payment_method=payment_method,
            )
        )
        return self.expense_repo.update(
            expense_id=expense_id,
            amount_paise=amount_paise,
            category_id=valid_cat_id,
            description=description,
            transaction_date=iso_date,
            payment_method=method,
        )

    def delete_expense(self, expense_id: int) -> None:
        self.expense_repo.delete(expense_id)

    def get_expense(self, expense_id: int) -> Optional[Expense]:
        return self.expense_repo.get_by_id(expense_id)

    def list_expenses(
        self,
        search: str = "",
        category_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        sort: str = "date_desc",
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Expense]:
        return self.expense_repo.list_filtered(
            search=search.strip(),
            category_id=category_id,
            start_date=start_date,
            end_date=end_date,
            sort=sort,
            limit=limit,
            offset=offset,
        )

    def total_paise(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        category_id: Optional[int] = None,
    ) -> int:
        return self.expense_repo.sum_paise(
            start_date=start_date,
            end_date=end_date,
            category_id=category_id,
        )
