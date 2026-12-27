"""Expense data model."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Expense:
    """Represents one expense record with an exact integer paise amount."""

    id: int
    amount_paise: int
    category_id: int
    category_name: str
    category_icon: str
    category_color: str
    description: str
    transaction_date: str  # ISO YYYY-MM-DD
    payment_method: str
    created_at: str
    updated_at: str
