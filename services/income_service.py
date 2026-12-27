"""Business logic for managing income records and income sources."""

from typing import Optional

from models.category import IncomeSource
from models.income import Income
from repositories.category_repository import CategoryRepository
from repositories.income_repository import IncomeRepository
from validation import (
    validate_amount_text,
    validate_category_name,
    validate_description,
    validate_iso_date,
)


class IncomeService:
    """Validates income operations before delegating to SQLite repositories."""

    def __init__(
        self,
        income_repo: IncomeRepository,
        category_repo: CategoryRepository,
    ) -> None:
        self.income_repo = income_repo
        self.category_repo = category_repo

    # ------------------------------------------------------------------
    # Income sources
    # ------------------------------------------------------------------

    def list_sources(self) -> list[IncomeSource]:
        return self.category_repo.list_income_sources()

    def create_source(self, name_raw: str) -> IncomeSource:
        name, error = validate_category_name(name_raw)
        if error:
            raise ValueError(error)
        return self.category_repo.create_income_source(name)

    def delete_source(self, source_id: int) -> None:
        self.category_repo.delete_income_source(source_id)

    # ------------------------------------------------------------------
    # Income CRUD
    # ------------------------------------------------------------------

    def _validate_fields(
        self,
        amount_raw: Optional[str],
        source_id: Optional[int],
        description_raw: Optional[str],
        date_raw: Optional[str],
    ) -> tuple[int, int, str, str]:
        amount_paise, amount_error = validate_amount_text(amount_raw)
        if amount_error or amount_paise is None:
            raise ValueError(amount_error or "Please enter a valid amount.")

        if source_id is None:
            raise ValueError("Please select an income source.")
        source = self.category_repo.get_income_source_by_id(source_id)
        if source is None:
            raise ValueError("The selected income source does not exist.")

        description, desc_error = validate_description(description_raw)
        if desc_error:
            raise ValueError(desc_error)

        iso_date, date_error = validate_iso_date(date_raw)
        if date_error or iso_date is None:
            raise ValueError(date_error or "Please select a valid date.")

        return amount_paise, source_id, description, iso_date

    def add_income(
        self,
        amount_raw: Optional[str],
        source_id: Optional[int],
        description_raw: Optional[str],
        transaction_date: Optional[str],
    ) -> Income:
        """Validate and persist a new income record in integer paise."""
        amount_paise, valid_source_id, description, iso_date = (
            self._validate_fields(
                amount_raw=amount_raw,
                source_id=source_id,
                description_raw=description_raw,
                date_raw=transaction_date,
            )
        )
        return self.income_repo.create(
            amount_paise=amount_paise,
            source_id=valid_source_id,
            description=description,
            transaction_date=iso_date,
        )

    def update_income(
        self,
        income_id: int,
        amount_raw: Optional[str],
        source_id: Optional[int],
        description_raw: Optional[str],
        transaction_date: Optional[str],
    ) -> Income:
        amount_paise, valid_source_id, description, iso_date = (
            self._validate_fields(
                amount_raw=amount_raw,
                source_id=source_id,
                description_raw=description_raw,
                date_raw=transaction_date,
            )
        )
        return self.income_repo.update(
            income_id=income_id,
            amount_paise=amount_paise,
            source_id=valid_source_id,
            description=description,
            transaction_date=iso_date,
        )

    def delete_income(self, income_id: int) -> None:
        self.income_repo.delete(income_id)

    def get_income(self, income_id: int) -> Optional[Income]:
        return self.income_repo.get_by_id(income_id)

    def list_income(
        self,
        search: str = "",
        source_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        sort: str = "date_desc",
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Income]:
        return self.income_repo.list_filtered(
            search=search.strip(),
            source_id=source_id,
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
    ) -> int:
        return self.income_repo.sum_paise(
            start_date=start_date,
            end_date=end_date,
        )
