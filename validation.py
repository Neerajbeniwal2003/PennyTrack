"""Input validation logic for PennyTrack forms.

This module contains pure Python code with NO Flet or database imports.
It preserves the existing `ExpenseValidationResult` and `validate_expense()`
API while also providing reusable validation helpers for dates, descriptions,
categories, income entries, and monthly budgets.
"""

from dataclasses import dataclass
from datetime import date
from typing import Optional

from constants import MAX_CATEGORY_NAME_LENGTH, MAX_DESCRIPTION_LENGTH
from money import format_paise, parse_rupees_to_paise


@dataclass
class ExpenseValidationResult:
    """Structured result returned after validating the expense form.

    Attributes:
        is_valid: True when all required fields pass validation.
        amount_paise: Exact positive integer amount in paise if valid, else None.
        category: Selected category name if provided, otherwise None.
        description: Trimmed optional description text.
        amount_error: Field-level error message for the Amount input.
        category_error: Field-level error message for the Category dropdown.
        message: Summary message suitable for the dashboard feedback area.
    """

    is_valid: bool
    amount_paise: Optional[int] = None
    category: Optional[str] = None
    description: str = ""
    amount_error: Optional[str] = None
    category_error: Optional[str] = None
    message: str = ""


def validate_amount_text(amount_raw: Optional[str]) -> tuple[Optional[int], Optional[str]]:
    """Validate raw rupee text and return `(amount_paise, error_message)`."""
    cleaned_amount = (amount_raw or "").strip()
    if not cleaned_amount:
        return None, "Please enter an amount."
    try:
        return parse_rupees_to_paise(cleaned_amount), None
    except ValueError as exc:
        return None, str(exc)


def validate_description(description_raw: Optional[str]) -> tuple[str, Optional[str]]:
    """Trim description text and enforce `MAX_DESCRIPTION_LENGTH`."""
    cleaned = (description_raw or "").strip()
    if len(cleaned) > MAX_DESCRIPTION_LENGTH:
        return cleaned, f"Description must be {MAX_DESCRIPTION_LENGTH} characters or fewer."
    return cleaned, None


def validate_iso_date(date_raw: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """Validate an ISO `YYYY-MM-DD` date string."""
    cleaned = (date_raw or "").strip()
    if not cleaned:
        return None, "Please select a valid date."
    try:
        parsed = date.fromisoformat(cleaned)
        if parsed.year < 2000 or parsed.year > 2100:
            return None, "Date year must be between 2000 and 2100."
        return parsed.isoformat(), None
    except ValueError:
        return None, "Enter a valid date in YYYY-MM-DD format."


def validate_category_name(name_raw: Optional[str]) -> tuple[str, Optional[str]]:
    """Validate a user-created expense category or income source name."""
    cleaned = (name_raw or "").strip()
    if not cleaned:
        return "", "Please enter a name."
    if len(cleaned) > MAX_CATEGORY_NAME_LENGTH:
        return cleaned, f"Name must be {MAX_CATEGORY_NAME_LENGTH} characters or fewer."
    return cleaned, None


def validate_month_year(month: int, year: int) -> Optional[str]:
    """Return an error message if month/year are outside supported bounds."""
    if not isinstance(month, int) or isinstance(month, bool) or not (1 <= month <= 12):
        return "Month must be between 1 and 12."
    if not isinstance(year, int) or isinstance(year, bool) or not (2000 <= year <= 2100):
        return "Year must be between 2000 and 2100."
    return None


def validate_expense(
    amount_raw: Optional[str],
    category: Optional[str],
    description_raw: Optional[str] = "",
) -> ExpenseValidationResult:
    """Validate raw values read from an expense form.

    Preserves the existing contract used by unit tests and callers:
    1. Trim whitespace around amount and description.
    2. Convert amount into exact integer paise via `parse_rupees_to_paise()`.
    3. Require a category and check description length.
    4. Return `ExpenseValidationResult` with integer `amount_paise` on success.
    """
    amount_paise, amount_error = validate_amount_text(amount_raw)
    cleaned_description, description_error = validate_description(description_raw)
    category_error: Optional[str] = None

    if not category:
        category_error = "Please select a category."

    if amount_error or category_error or description_error:
        if amount_error and category_error:
            summary = "Please enter a valid positive amount and select a category."
        else:
            summary = (
                amount_error
                or category_error
                or description_error
                or "Please check your entries."
            )

        return ExpenseValidationResult(
            is_valid=False,
            amount_error=amount_error,
            category_error=category_error,
            message=summary,
        )

    formatted_amount = format_paise(amount_paise)
    if cleaned_description:
        success_message = (
            f"Expense validated: {formatted_amount} for {category} "
            f"— {cleaned_description}. (Not saved permanently yet.)"
        )
    else:
        success_message = (
            f"Expense validated: {formatted_amount} for {category}. "
            "(Not saved permanently yet.)"
        )

    return ExpenseValidationResult(
        is_valid=True,
        amount_paise=amount_paise,
        category=category,
        description=cleaned_description,
        message=success_message,
    )
