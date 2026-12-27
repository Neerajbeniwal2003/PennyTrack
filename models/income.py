"""Income data model."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Income:
    """Represents one income record with an exact integer paise amount."""

    id: int
    amount_paise: int
    source_id: int
    source_name: str
    description: str
    transaction_date: str  # ISO YYYY-MM-DD
    created_at: str
    updated_at: str
