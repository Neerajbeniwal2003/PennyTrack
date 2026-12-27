"""Analytics, dashboard summary, and unified transaction query service.

Every monetary calculation in this module uses exact integer paise directly
from SQLite aggregates — never floating-point currency sums.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from models.transaction import TransactionRecord
from repositories.budget_repository import BudgetRepository
from repositories.expense_repository import ExpenseRepository
from repositories.income_repository import IncomeRepository


def month_date_bounds(year: int, month: int) -> tuple[str, str]:
    """Return inclusive ISO `(start_date, end_date)` for a given month."""
    last_day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last_day:02d}"


def _shift_month(year: int, month: int, delta_months: int) -> tuple[int, int]:
    total = (year * 12 + (month - 1)) + delta_months
    return total // 12, (total % 12) + 1


def preset_date_range(preset: str, today: Optional[date] = None) -> tuple[str, str]:
    """Compute inclusive ISO date bounds for common analytics presets."""
    ref = today or date.today()
    if preset == "this_month":
        return month_date_bounds(ref.year, ref.month)
    if preset == "previous_month":
        y, m = _shift_month(ref.year, ref.month, -1)
        return month_date_bounds(y, m)
    if preset == "last_3_months":
        y, m = _shift_month(ref.year, ref.month, -2)
        start, _ = month_date_bounds(y, m)
        _, end = month_date_bounds(ref.year, ref.month)
        return start, end
    if preset == "last_6_months":
        y, m = _shift_month(ref.year, ref.month, -5)
        start, _ = month_date_bounds(y, m)
        _, end = month_date_bounds(ref.year, ref.month)
        return start, end
    return month_date_bounds(ref.year, ref.month)


def _iter_months_between(start_iso: str, end_iso: str) -> list[str]:
    """Return every `YYYY-MM` label from start_iso through end_iso inclusive."""
    start = date.fromisoformat(start_iso)
    end = date.fromisoformat(end_iso)
    if start > end:
        return []
    months: list[str] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        months.append(f"{y:04d}-{m:02d}")
        y, m = _shift_month(y, m, 1)
    return months


def format_month_label(ym: str) -> str:
    """Turn `'2026-12'` into `'Dec 2026'`."""
    year_str, month_str = ym.split("-")
    return f"{calendar.month_abbr[int(month_str)]} {year_str}"


@dataclass(frozen=True)
class CategoryBreakdownItem:
    category_id: int
    category_name: str
    category_icon: str
    category_color: str
    total_paise: int
    count: int
    percent: int  # Whole-number share of total expenses (0..100)


@dataclass(frozen=True)
class MonthlyComparisonPoint:
    month_key: str  # YYYY-MM
    label: str  # e.g., "Dec 2026"
    income_paise: int
    expense_paise: int


@dataclass(frozen=True)
class DashboardSummary:
    total_income_paise: int
    total_expense_paise: int
    balance_paise: int
    month_income_paise: int
    month_expense_paise: int
    today_expense_paise: int
    week_expense_paise: int
    monthly_budget_paise: Optional[int]
    remaining_budget_paise: Optional[int]
    category_breakdown: list[CategoryBreakdownItem]
    monthly_trend: list[MonthlyComparisonPoint]
    recent_transactions: list[TransactionRecord]


@dataclass(frozen=True)
class AnalyticsReport:
    start_date: str
    end_date: str
    total_income_paise: int
    total_expense_paise: int
    net_paise: int
    days_in_period: int
    average_daily_expense_paise: int
    category_breakdown: list[CategoryBreakdownItem]
    monthly_comparison: list[MonthlyComparisonPoint]


class AnalyticsService:
    """Computes dashboard summaries, analytics reports, and merged transactions."""

    def __init__(
        self,
        expense_repo: ExpenseRepository,
        income_repo: IncomeRepository,
        budget_repo: BudgetRepository,
    ) -> None:
        self.expense_repo = expense_repo
        self.income_repo = income_repo
        self.budget_repo = budget_repo

    def list_transactions(
        self,
        search: str = "",
        tx_type: str = "all",  # "all", "expense", "income"
        category_id: Optional[int] = None,
        source_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        sort: str = "date_desc",
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> tuple[list[TransactionRecord], int]:
        """Return `(page_records, total_matching_count)` for unified history."""
        records: list[TransactionRecord] = []

        if tx_type in ("all", "expense") and source_id is None:
            for exp in self.expense_repo.list_filtered(
                search=search.strip(),
                category_id=category_id,
                start_date=start_date,
                end_date=end_date,
                sort=sort,
            ):
                records.append(
                    TransactionRecord(
                        record_id=exp.id,
                        transaction_type="expense",
                        amount_paise=exp.amount_paise,
                        label=exp.category_name,
                        category_or_source_id=exp.category_id,
                        description=exp.description,
                        transaction_date=exp.transaction_date,
                        payment_method=exp.payment_method,
                        icon=exp.category_icon,
                        color=exp.category_color,
                        created_at=exp.created_at,
                        updated_at=exp.updated_at,
                        is_expense=True,
                        category_id=exp.category_id,
                    )
                )

        if tx_type in ("all", "income") and category_id is None:
            for inc in self.income_repo.list_filtered(
                search=search.strip(),
                source_id=source_id,
                start_date=start_date,
                end_date=end_date,
                sort=sort,
            ):
                records.append(
                    TransactionRecord(
                        record_id=inc.id,
                        transaction_type="income",
                        amount_paise=inc.amount_paise,
                        label=inc.source_name,
                        category_or_source_id=inc.source_id,
                        description=inc.description,
                        transaction_date=inc.transaction_date,
                        payment_method="",
                        icon="trending_up",
                        color="#16A34A",
                        created_at=inc.created_at,
                        updated_at=inc.updated_at,
                        is_expense=False,
                        source_id=inc.source_id,
                    )
                )

        if sort == "date_asc":
            records.sort(key=lambda r: (r.transaction_date, r.record_id))
        elif sort == "amount_desc":
            records.sort(key=lambda r: (-r.amount_paise, r.transaction_date, -r.record_id))
        elif sort == "amount_asc":
            records.sort(key=lambda r: (r.amount_paise, r.transaction_date, r.record_id))
        else:
            records.sort(
                key=lambda r: (r.transaction_date, r.created_at, r.record_id),
                reverse=True,
            )

        total_count = len(records)
        if limit is not None:
            return records[offset : offset + limit], total_count
        return records, total_count

    def _build_category_breakdown(
        self, start_date: str, end_date: str
    ) -> list[CategoryBreakdownItem]:
        raw_rows = self.expense_repo.category_totals(start_date, end_date)
        grand_total = sum(int(row["total_paise"]) for row in raw_rows)
        items: list[CategoryBreakdownItem] = []
        for row in raw_rows:
            total = int(row["total_paise"])
            pct = (total * 100) // grand_total if grand_total > 0 else 0
            items.append(
                CategoryBreakdownItem(
                    category_id=int(row["category_id"]),
                    category_name=str(row["category_name"]),
                    category_icon=str(row["category_icon"]),
                    category_color=str(row["category_color"]),
                    total_paise=total,
                    count=int(row["count"]),
                    percent=pct,
                )
            )
        return items

    def _build_monthly_series(
        self, start_date: str, end_date: str
    ) -> list[MonthlyComparisonPoint]:
        expense_map = self.expense_repo.monthly_totals(start_date, end_date)
        income_map = self.income_repo.monthly_totals(start_date, end_date)
        series: list[MonthlyComparisonPoint] = []
        for ym in _iter_months_between(start_date, end_date):
            series.append(
                MonthlyComparisonPoint(
                    month_key=ym,
                    label=format_month_label(ym),
                    income_paise=income_map.get(ym, 0),
                    expense_paise=expense_map.get(ym, 0),
                )
            )
        return series

    def get_dashboard_summary(
        self,
        selected_year: Optional[int] = None,
        selected_month: Optional[int] = None,
        today: Optional[date] = None,
    ) -> DashboardSummary:
        """Calculate every metric displayed on the PennyTrack Dashboard."""
        ref = today or date.today()
        year = selected_year or ref.year
        month = selected_month or ref.month

        today_iso = ref.isoformat()
        week_start_iso = (ref - timedelta(days=ref.weekday())).isoformat()
        month_start, month_end = month_date_bounds(year, month)

        # All-time balance uses separate income and expense sums.
        total_income = self.income_repo.sum_paise()
        total_expense = self.expense_repo.sum_paise()
        balance = total_income - total_expense

        month_income = self.income_repo.sum_paise(month_start, month_end)
        month_expense = self.expense_repo.sum_paise(month_start, month_end)
        today_expense = self.expense_repo.sum_paise(today_iso, today_iso)
        week_expense = self.expense_repo.sum_paise(week_start_iso, today_iso)

        total_budget = self.budget_repo.get_total_budget(month, year)
        budget_amount = total_budget.amount_paise if total_budget else None
        remaining_budget = (
            budget_amount - month_expense if budget_amount is not None else None
        )

        # 6-month trend ending in the selected month.
        trend_start_y, trend_start_m = _shift_month(year, month, -5)
        trend_start, _ = month_date_bounds(trend_start_y, trend_start_m)
        monthly_trend = self._build_monthly_series(trend_start, month_end)

        category_breakdown = self._build_category_breakdown(month_start, month_end)
        recent, _ = self.list_transactions(sort="date_desc", limit=6)

        return DashboardSummary(
            total_income_paise=total_income,
            total_expense_paise=total_expense,
            balance_paise=balance,
            month_income_paise=month_income,
            month_expense_paise=month_expense,
            today_expense_paise=today_expense,
            week_expense_paise=week_expense,
            monthly_budget_paise=budget_amount,
            remaining_budget_paise=remaining_budget,
            category_breakdown=category_breakdown,
            monthly_trend=monthly_trend,
            recent_transactions=recent,
        )

    def get_analytics_report(
        self, start_date: str, end_date: str
    ) -> AnalyticsReport:
        """Compute full analytics report for an arbitrary inclusive date range."""
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        if start > end:
            raise ValueError("Start date cannot be after end date.")

        total_income = self.income_repo.sum_paise(start_date, end_date)
        total_expense = self.expense_repo.sum_paise(start_date, end_date)
        days = (end - start).days + 1
        # Exact integer division for average daily spend in paise.
        avg_daily = total_expense // days if days > 0 else 0

        return AnalyticsReport(
            start_date=start_date,
            end_date=end_date,
            total_income_paise=total_income,
            total_expense_paise=total_expense,
            net_paise=total_income - total_expense,
            days_in_period=days,
            average_daily_expense_paise=avg_daily,
            category_breakdown=self._build_category_breakdown(start_date, end_date),
            monthly_comparison=self._build_monthly_series(start_date, end_date),
        )
