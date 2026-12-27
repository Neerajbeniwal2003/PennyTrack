"""Shared application context passed to all PennyTrack UI pages and dialogs."""

from dataclasses import dataclass
from typing import Callable

import flet as ft

from database import DatabaseManager
from money import format_paise
from services.analytics_service import AnalyticsService
from services.budget_service import BudgetService
from services.expense_service import ExpenseService
from services.export_service import ExportService
from services.income_service import IncomeService
from services.settings_service import SettingsService
from ui.theme import Palette, get_palette


@dataclass
class AppContext:
    """Wires services, active theme, currency formatting, and shell callbacks."""

    page: ft.Page
    db: DatabaseManager
    expense_service: ExpenseService
    income_service: IncomeService
    budget_service: BudgetService
    analytics_service: AnalyticsService
    export_service: ExportService
    settings_service: SettingsService
    file_picker: ft.FilePicker
    navigate_to: Callable[[int], None]
    refresh_app: Callable[[], None]
    apply_theme: Callable[[str], None]

    @property
    def palette(self) -> Palette:
        return get_palette(self.settings_service.get_theme_mode())

    @property
    def currency_symbol(self) -> str:
        return self.settings_service.get_currency_symbol()

    def money(self, amount_paise: int) -> str:
        """Format exact integer paise using the user's selected currency symbol."""
        return format_paise(amount_paise, currency_symbol=self.currency_symbol)

    def show_toast(self, message: str, kind: str = "success") -> None:
        """Show a clean SnackBar toast (`kind`: 'success', 'error', 'info', 'warning')."""
        pal = self.palette
        if kind == "error":
            bgcolor = pal.error_color
        elif kind == "warning":
            bgcolor = pal.warning_color
        elif kind == "info":
            bgcolor = pal.accent_blue
        else:
            bgcolor = pal.income_color

        snack = ft.SnackBar(
            content=ft.Text(message, color=ft.Colors.WHITE, size=13),
            bgcolor=bgcolor,
            show_close_icon=True,
            close_icon_color=ft.Colors.WHITE,
        )
        self.page.show_dialog(snack)
