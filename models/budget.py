"""Budget and budget progress data models."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Budget:
    """Represents a monthly total budget (`category_id=None`) or category budget."""

    id: int
    month: int
    year: int
    category_id: Optional[int]
    category_name: Optional[str]
    category_color: Optional[str]
    amount_paise: int
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class BudgetProgress:
    """Calculated spending progress for a single budget using integer paise."""

    budget: Budget
    spent_paise: int
    remaining_paise: int
    percent_used: int  # Whole-number percentage computed with integer math
    status: str  # "ok", "warning", or "exceeded"
