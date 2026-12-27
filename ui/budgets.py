"""Monthly Budgets page with total and category spending limits and warnings."""

import calendar
from datetime import date

import flet as ft

from models.budget import BudgetProgress
from ui.components.cards import empty_state, icon_badge, page_header, surface_card
from ui.components.dialogs import open_budget_dialog, open_confirm_dialog
from ui.context import AppContext
from ui.theme import primary_button_style


class BudgetsView:
    """Manage monthly overall and category budgets with real-time progress."""

    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx
        today = date.today()
        self.selected_year = today.year
        self.selected_month = today.month

    def _shift_month(self, delta: int) -> None:
        total = (self.selected_year * 12 + (self.selected_month - 1)) + delta
        self.selected_year = total // 12
        self.selected_month = (total % 12) + 1
        self.ctx.refresh_app()

    def _progress_card(self, item: BudgetProgress, warning_pct: int, limit_pct: int) -> ft.Container:
        pal = self.ctx.palette
        is_total = item.budget.category_id is None
        title = "Total Monthly Budget" if is_total else (item.budget.category_name or "Category")

        if item.status == "exceeded":
            bar_color = pal.expense_color
            badge_bg = pal.error_soft
            badge_text = f"Over limit (≥{limit_pct}%)"
            badge_color = pal.error_color
        elif item.status == "warning":
            bar_color = pal.warning_color
            badge_bg = pal.warning_soft
            badge_text = f"Near limit (≥{warning_pct}%)"
            badge_color = pal.warning_color
        else:
            bar_color = pal.accent_blue if is_total else (item.budget.category_color or pal.accent_blue)
            badge_bg = pal.accent_blue_soft
            badge_text = "On track"
            badge_color = pal.accent_blue

        def _edit(_e, b=item.budget):
            open_budget_dialog(self.ctx, self.selected_month, self.selected_year, budget=b)

        def _delete(_e, b=item.budget, t=title):
            open_confirm_dialog(
                self.ctx,
                title="Delete Budget?",
                message=f"Remove '{t}' for {calendar.month_name[self.selected_month]} {self.selected_year}?",
                confirm_label="Delete",
                on_confirm=lambda bid=b.id: self._delete_budget(bid),
            )

        remaining_color = pal.expense_color if item.remaining_paise < 0 else pal.income_color
        bar_value = min(item.spent_paise / item.budget.amount_paise, 1.0) if item.budget.amount_paise > 0 else 0.0

        return surface_card(
            palette=pal,
            col={"xs": 12} if is_total else {"xs": 12, "md": 6},
            padding=20,
            content=ft.Column(
                spacing=12,
                tight=True,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Row(
                                spacing=10,
                                expand=True,
                                controls=[
                                    icon_badge(
                                        icon=(
                                            ft.Icons.SAVINGS_OUTLINED
                                            if is_total
                                            else ft.Icons.CATEGORY_OUTLINED
                                        ),
                                        icon_color=bar_color,
                                        bg_color=badge_bg,
                                        size=38,
                                        icon_size=19,
                                        radius=10,
                                    ),
                                    ft.Column(
                                        spacing=2,
                                        tight=True,
                                        expand=True,
                                        controls=[
                                            ft.Text(
                                                title,
                                                size=15,
                                                weight=ft.FontWeight.BOLD,
                                                color=pal.text_primary,
                                                max_lines=1,
                                                overflow=ft.TextOverflow.ELLIPSIS,
                                            ),
                                            ft.Container(
                                                bgcolor=badge_bg,
                                                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                                border_radius=ft.BorderRadius.all(6),
                                                content=ft.Text(
                                                    badge_text,
                                                    size=11,
                                                    weight=ft.FontWeight.W_600,
                                                    color=badge_color,
                                                ),
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                            ft.Row(
                                spacing=0,
                                controls=[
                                    ft.IconButton(
                                        icon=ft.Icons.EDIT_OUTLINED,
                                        icon_size=18,
                                        tooltip="Edit budget",
                                        on_click=_edit,
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                                        icon_size=18,
                                        icon_color=pal.expense_color,
                                        tooltip="Delete budget",
                                        on_click=_delete,
                                    ),
                                ],
                            ),
                        ],
                    ),
                    ft.ProgressBar(
                        value=bar_value,
                        bar_height=10,
                        color=bar_color,
                        bgcolor=pal.bg_subtle,
                        border_radius=ft.BorderRadius.all(5),
                    ),
                    ft.ResponsiveRow(
                        spacing=8,
                        run_spacing=6,
                        controls=[
                            self._metric("Budget", self.ctx.money(item.budget.amount_paise), pal.text_primary),
                            self._metric("Spent", self.ctx.money(item.spent_paise), pal.expense_color),
                            self._metric("Remaining", self.ctx.money(item.remaining_paise), remaining_color),
                            self._metric("Used", f"{item.percent_used}%", badge_color),
                        ],
                    ),
                ],
            ),
        )

    def _metric(self, label: str, value: str, color: str) -> ft.Column:
        pal = self.ctx.palette
        return ft.Column(
            col={"xs": 6, "sm": 3},
            spacing=2,
            tight=True,
            controls=[
                ft.Text(label, size=11, color=pal.text_muted),
                ft.Text(value, size=14, weight=ft.FontWeight.BOLD, color=color),
            ],
        )

    def _delete_budget(self, budget_id: int) -> None:
        try:
            self.ctx.budget_service.delete_budget(budget_id)
            self.ctx.show_toast("Budget deleted.", kind="info")
        except Exception:
            self.ctx.show_toast("Could not delete budget.", kind="error")
        self.ctx.refresh_app()

    def build(self) -> ft.Column:
        pal = self.ctx.palette
        warning_pct = self.ctx.settings_service.get_budget_warning_percent()
        limit_pct = self.ctx.settings_service.get_budget_limit_percent()
        month_label = f"{calendar.month_name[self.selected_month]} {self.selected_year}"

        progress_items = self.ctx.budget_service.list_progress_for_month(
            month=self.selected_month,
            year=self.selected_year,
            warning_percent=warning_pct,
            limit_percent=limit_pct,
        )

        month_bar = ft.Container(
            bgcolor=pal.bg_card,
            border=ft.Border.all(1, pal.border_subtle),
            border_radius=ft.BorderRadius.all(12),
            padding=ft.Padding.symmetric(horizontal=4, vertical=2),
            content=ft.Row(
                tight=True,
                spacing=2,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
                        icon_size=20,
                        padding=ft.Padding.all(4),
                        tooltip="Previous month",
                        on_click=lambda _e: self._shift_month(-1),
                    ),
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=4),
                        content=ft.Text(
                            month_label,
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=pal.text_primary,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ),
                    ft.IconButton(
                        icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
                        icon_size=20,
                        padding=ft.Padding.all(4),
                        tooltip="Next month",
                        on_click=lambda _e: self._shift_month(1),
                    ),
                ],
            ),
        )

        header = page_header(
            palette=pal,
            title="Budgets",
            subtitle=f"Track total and category limits (warning at {warning_pct}%, limit at {limit_pct}%).",
            actions=[
                month_bar,
                ft.FilledButton(
                    content="Add Budget",
                    icon=ft.Icons.ADD_ROUNDED,
                    height=42,
                    on_click=lambda _e: open_budget_dialog(
                        self.ctx, self.selected_month, self.selected_year
                    ),
                    style=primary_button_style(pal),
                ),
            ],
        )

        if progress_items:
            body: ft.Control = ft.ResponsiveRow(
                spacing=14,
                run_spacing=14,
                controls=[
                    self._progress_card(item, warning_pct, limit_pct)
                    for item in progress_items
                ],
            )
        else:
            body = surface_card(
                palette=pal,
                content=empty_state(
                    palette=pal,
                    icon=ft.Icons.SAVINGS_OUTLINED,
                    title=f"No budgets set for {month_label}",
                    subtitle="Create an overall monthly spending limit or category-specific targets.",
                    action=ft.FilledButton(
                        content="Create Monthly Budget",
                        icon=ft.Icons.ADD_ROUNDED,
                        on_click=lambda _e: open_budget_dialog(
                            self.ctx, self.selected_month, self.selected_year
                        ),
                        style=primary_button_style(pal),
                    ),
                ),
            )

        return ft.Column(
            spacing=18,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[header, body],
        )
