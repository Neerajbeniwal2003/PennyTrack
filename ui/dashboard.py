"""Dashboard page displaying real-time summaries, quick actions, charts, and recent activity."""

import calendar
from datetime import date

import flet as ft

from ui.components.cards import (
    empty_state,
    icon_badge,
    kpi_card,
    page_header,
    surface_card,
)
from ui.components.charts import (
    category_breakdown_chart,
    income_vs_expense_chart,
    monthly_trend_chart,
)
from ui.components.dialogs import (
    open_expense_dialog,
    open_income_dialog,
    open_transaction_detail_dialog,
)
from ui.context import AppContext
from ui.theme import primary_button_style, resolve_icon


class DashboardView:
    """Stateful controller rendering the PennyTrack Dashboard from SQLite."""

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

    def build(self) -> ft.Column:
        pal = self.ctx.palette
        summary = self.ctx.analytics_service.get_dashboard_summary(
            selected_year=self.selected_year,
            selected_month=self.selected_month,
        )
        month_label = f"{calendar.month_name[self.selected_month]} {self.selected_year}"

        # --- Header with month switcher ---
        # Keep month label single-line with compact buttons so long month names
        # like "September 2026" never clip or wrap on 360px phones.
        month_picker_bar = ft.Container(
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
            title="Dashboard",
            subtitle="Live overview of your balance, spending, budgets, and trends.",
            actions=[month_picker_bar],
        )

        # --- Quick actions ---
        quick_actions = ft.Row(
            spacing=10,
            wrap=True,
            controls=[
                ft.FilledButton(
                    content="Add Expense",
                    icon=ft.Icons.ADD_ROUNDED,
                    height=44,
                    on_click=lambda _e: open_expense_dialog(self.ctx),
                    style=primary_button_style(pal),
                ),
                ft.FilledButton(
                    content="Add Income",
                    icon=ft.Icons.TRENDING_UP_ROUNDED,
                    height=44,
                    on_click=lambda _e: open_income_dialog(self.ctx),
                    style=ft.ButtonStyle(
                        bgcolor=pal.income_color,
                        color=ft.Colors.WHITE,
                        shape=ft.RoundedRectangleBorder(
                            radius=ft.BorderRadius.all(12)
                        ),
                        text_style=ft.TextStyle(size=14, weight=ft.FontWeight.W_600),
                    ),
                ),
                ft.OutlinedButton(
                    content="View All Transactions",
                    icon=ft.Icons.RECEIPT_LONG_OUTLINED,
                    height=44,
                    on_click=lambda _e: self.ctx.navigate_to(1),
                    style=ft.ButtonStyle(
                        shape=ft.RoundedRectangleBorder(
                            radius=ft.BorderRadius.all(12)
                        ),
                    ),
                ),
            ],
        )

        # --- Primary financial summary KPIs ---
        if summary.monthly_budget_paise is not None and summary.remaining_budget_paise is not None:
            rem_value = self.ctx.money(summary.remaining_budget_paise)
            rem_caption = f"of {self.ctx.money(summary.monthly_budget_paise)} budget"
            rem_color = (
                pal.expense_color
                if summary.remaining_budget_paise < 0
                else pal.text_primary
            )
            rem_icon_color = (
                pal.expense_color
                if summary.remaining_budget_paise < 0
                else pal.accent_blue
            )
            rem_icon_bg = (
                pal.expense_soft
                if summary.remaining_budget_paise < 0
                else pal.accent_blue_soft
            )
        else:
            rem_value = "Not set"
            rem_caption = "Create a monthly budget"
            rem_color = pal.text_muted
            rem_icon_color = pal.text_muted
            rem_icon_bg = pal.bg_subtle

        balance_color = (
            pal.expense_color if summary.balance_paise < 0 else pal.text_primary
        )

        kpi_grid = ft.ResponsiveRow(
            spacing=14,
            run_spacing=14,
            controls=[
                kpi_card(
                    palette=pal,
                    title="Total Balance",
                    value=self.ctx.money(summary.balance_paise),
                    caption="All income minus expenses",
                    icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                    icon_color=pal.accent_blue,
                    icon_bg=pal.accent_blue_soft,
                    value_color=balance_color,
                ),
                kpi_card(
                    palette=pal,
                    title="Total Income",
                    value=self.ctx.money(summary.total_income_paise),
                    caption=f"{month_label}: {self.ctx.money(summary.month_income_paise)}",
                    icon=ft.Icons.TRENDING_UP_ROUNDED,
                    icon_color=pal.income_color,
                    icon_bg=pal.income_soft,
                ),
                kpi_card(
                    palette=pal,
                    title="Total Expenses",
                    value=self.ctx.money(summary.total_expense_paise),
                    caption=f"{month_label}: {self.ctx.money(summary.month_expense_paise)}",
                    icon=ft.Icons.TRENDING_DOWN_ROUNDED,
                    icon_color=pal.expense_color,
                    icon_bg=pal.expense_soft,
                ),
                kpi_card(
                    palette=pal,
                    title="Remaining Budget",
                    value=rem_value,
                    caption=rem_caption,
                    icon=ft.Icons.SAVINGS_OUTLINED,
                    icon_color=rem_icon_color,
                    icon_bg=rem_icon_bg,
                    value_color=rem_color,
                ),
            ],
        )

        # --- Time-based expense overview ---
        time_overview = surface_card(
            palette=pal,
            padding=18,
            content=ft.ResponsiveRow(
                spacing=14,
                run_spacing=12,
                controls=[
                    self._mini_stat("Today's Expenses", self.ctx.money(summary.today_expense_paise)),
                    self._mini_stat("This Week's Expenses", self.ctx.money(summary.week_expense_paise)),
                    self._mini_stat(f"{month_label} Expenses", self.ctx.money(summary.month_expense_paise)),
                ],
            ),
        )

        # --- Analytics charts ---
        charts_row = ft.ResponsiveRow(
            spacing=14,
            run_spacing=14,
            controls=[
                surface_card(
                    palette=pal,
                    col={"xs": 12, "md": 5},
                    content=ft.Column(
                        spacing=14,
                        tight=True,
                        controls=[
                            ft.Text(
                                f"Income vs Expenses · {month_label}",
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                            income_vs_expense_chart(
                                palette=pal,
                                income_paise=summary.month_income_paise,
                                expense_paise=summary.month_expense_paise,
                                format_money=self.ctx.money,
                            ),
                        ],
                    ),
                ),
                surface_card(
                    palette=pal,
                    col={"xs": 12, "md": 7},
                    content=ft.Column(
                        spacing=14,
                        tight=True,
                        controls=[
                            ft.Text(
                                "Monthly Spending Trend (6 Months)",
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                            monthly_trend_chart(
                                palette=pal,
                                points=summary.monthly_trend,
                                format_money=self.ctx.money,
                                show_income=True,
                            ),
                        ],
                    ),
                ),
            ],
        )

        # --- Category breakdown & recent transactions ---
        if summary.recent_transactions:
            recent_items: list[ft.Control] = []
            for idx, rec in enumerate(summary.recent_transactions):
                amount_prefix = "-" if rec.is_expense else "+"
                amount_color = pal.expense_color if rec.is_expense else pal.income_color
                subtitle_parts = [rec.transaction_date]
                if rec.description:
                    subtitle_parts.append(rec.description)

                def _open_detail(_e, r=rec):
                    open_transaction_detail_dialog(self.ctx, r.record_id, r.is_expense)

                recent_items.append(
                    ft.Container(
                        ink=True,
                        on_click=_open_detail,
                        padding=ft.Padding.symmetric(vertical=8, horizontal=4),
                        border_radius=ft.BorderRadius.all(10),
                        content=ft.Row(
                            spacing=12,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                icon_badge(
                                    icon=resolve_icon(rec.icon),
                                    icon_color=rec.color if rec.is_expense else pal.income_color,
                                    bg_color=(
                                        ft.Colors.with_opacity(0.12, rec.color)
                                        if rec.is_expense
                                        else pal.income_soft
                                    ),
                                    size=38,
                                    icon_size=18,
                                    radius=10,
                                ),
                                ft.Column(
                                    expand=True,
                                    spacing=2,
                                    tight=True,
                                    controls=[
                                        ft.Text(
                                            rec.label,
                                            size=14,
                                            weight=ft.FontWeight.W_600,
                                            color=pal.text_primary,
                                            max_lines=1,
                                            overflow=ft.TextOverflow.ELLIPSIS,
                                        ),
                                        ft.Text(
                                            " · ".join(subtitle_parts),
                                            size=12,
                                            color=pal.text_muted,
                                            max_lines=1,
                                            overflow=ft.TextOverflow.ELLIPSIS,
                                        ),
                                    ],
                                ),
                                ft.Text(
                                    f"{amount_prefix}{self.ctx.money(rec.amount_paise)}",
                                    size=14,
                                    weight=ft.FontWeight.BOLD,
                                    color=amount_color,
                                ),
                            ],
                        ),
                    )
                )
                if idx < len(summary.recent_transactions) - 1:
                    recent_items.append(ft.Divider(height=1, color=pal.border_subtle))
            recent_content: ft.Control = ft.Column(spacing=2, tight=True, controls=recent_items)
        else:
            recent_content = empty_state(
                palette=pal,
                icon=ft.Icons.RECEIPT_LONG_OUTLINED,
                title="No transactions yet",
                subtitle="Record your first expense or income to see your live activity here.",
                action=ft.FilledButton(
                    content="Add First Expense",
                    icon=ft.Icons.ADD_ROUNDED,
                    on_click=lambda _e: open_expense_dialog(self.ctx),
                    style=primary_button_style(pal),
                ),
            )

        lower_row = ft.ResponsiveRow(
            spacing=14,
            run_spacing=14,
            controls=[
                surface_card(
                    palette=pal,
                    col={"xs": 12, "md": 5},
                    content=ft.Column(
                        spacing=14,
                        tight=True,
                        controls=[
                            ft.Text(
                                f"Category Breakdown · {month_label}",
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                            category_breakdown_chart(
                                palette=pal,
                                items=summary.category_breakdown,
                                format_money=self.ctx.money,
                                max_items=6,
                            ),
                        ],
                    ),
                ),
                surface_card(
                    palette=pal,
                    col={"xs": 12, "md": 7},
                    content=ft.Column(
                        spacing=10,
                        tight=True,
                        controls=[
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Text(
                                        "Recent Transactions",
                                        size=15,
                                        weight=ft.FontWeight.BOLD,
                                        color=pal.text_primary,
                                    ),
                                    ft.TextButton(
                                        content="See all",
                                        on_click=lambda _e: self.ctx.navigate_to(1),
                                    ),
                                ],
                            ),
                            recent_content,
                        ],
                    ),
                ),
            ],
        )

        return ft.Column(
            spacing=18,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                header,
                quick_actions,
                kpi_grid,
                time_overview,
                charts_row,
                lower_row,
            ],
        )

    def _mini_stat(self, label: str, value: str) -> ft.Container:
        pal = self.ctx.palette
        return ft.Container(
            col={"xs": 12, "sm": 4},
            bgcolor=pal.bg_subtle,
            border_radius=ft.BorderRadius.all(12),
            padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            content=ft.Column(
                spacing=4,
                tight=True,
                controls=[
                    ft.Text(label, size=12, color=pal.text_muted),
                    ft.Text(
                        value,
                        size=18,
                        weight=ft.FontWeight.BOLD,
                        color=pal.text_primary,
                    ),
                ],
            ),
        )
