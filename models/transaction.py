"""Unified transaction view model for history, dashboard, and CSV export."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class TransactionRecord:
    """Read-only combined representation of an expense or income entry.

    Income and expenses remain stored in separate SQLite tables; this model
    is only used when displaying a merged chronological list or exporting CSV.
    """

    record_id: int
    transaction_type: str  # "expense" or "income"
    amount_paise: int
    label: str  # Category name for expenses, source name for income
    category_or_source_id: int
    description: str
    transaction_date: str  # ISO YYYY-MM-DD
    payment_method: str
    icon: str
    color: str
    created_at: str
    updated_at: str
    is_expense: bool
    category_id: Optional[int] = None
    source_id: Optional[int] = None
