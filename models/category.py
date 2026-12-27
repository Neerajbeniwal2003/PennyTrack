"""Category and income source data models."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ExpenseCategory:
    """Represents a category assigned to expenses (e.g., Food, Bills)."""

    id: int
    name: str
    icon: str
    color: str
    is_default: bool = False


@dataclass(frozen=True)
class IncomeSource:
    """Represents the source of an income entry (e.g., Salary, Freelancing)."""

    id: int
    name: str
    is_default: bool = False
