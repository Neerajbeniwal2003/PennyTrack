"""Analytics and reporting page powered by exact SQLite aggregates."""

import flet as ft

from services.analytics_service import preset_date_range
from ui.components.cards import empty_state, kpi_card, page_header, surface_card
from ui.components.charts import (
    category_breakdown_chart,
    income_vs_expense_chart,
    monthly_trend_chart,
)
from ui.context import AppContext
from ui.theme import input_border, primary_button_style, resolve_icon
from validation import validate_iso_date


class AnalyticsView:
    """Interactive analytics with preset and custom date ranges."""

    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx
        self.preset = "this_month"
        start, end = preset_date_range("this_month")
        self.custom_start = start
        self.custom_end = end

    def _active_range(self) -> tuple[str, str]:
        if self.preset == "custom":
            return self.custom_start, self.custom_end
        return preset_date_range(self.preset)

    def _select_preset(self, preset: str) -> None:
        self.preset = preset
        if preset != "custom":
            self.custom_start, self.custom_end = preset_date_range(preset)
        self.ctx.refresh_app()

    def build(self) -> ft.Column:
        pal = self.ctx.palette
        border = input_border(pal)
        start_date, end_date = self._active_range()
        report = self.ctx.analytics_service.get_analytics_report(start_date, end_date)

        header = page_header(
            palette=pal,
            title="Analytics & Reports",
            subtitle=f"Exact financial breakdown from {report.start_date} to {report.end_date} ({report.days_in_period} day(s)).",
        )

        # --- Period selector controls ---
        pad = ft.Padding.symmetric(horizontal=12, vertical=10)
        preset_dd = ft.Dropdown(
            label="Period",
            value=self.preset,
            options=[
                ft.DropdownOption(key="this_month", text="This month"),
                ft.DropdownOption(key="previous_month", text="Previous month"),
                ft.DropdownOption(key="last_3_months", text="Last 3 months"),
                ft.DropdownOption(key="last_6_months", text="Last 6 months"),
                ft.DropdownOption(key="custom", text="Custom date range"),
            ],
            border=border,
            dense=True,
            text_size=13,
            content_padding=pad,
            on_select=lambda e: self._select_preset(e.control.value or "this_month"),
        )
        start_field = ft.TextField(
            label="Start Date",
            hint_text="YYYY-MM-DD",
            value=start_date,
            border=border,
            dense=True,
            text_size=13,
            content_padding=pad,
            disabled=(self.preset != "custom"),
        )
        end_field = ft.TextField(
            label="End Date",
            hint_text="YYYY-MM-DD",
            value=end_date,
            border=border,
            dense=True,
            text_size=13,
            content_padding=pad,
            disabled=(self.preset != "custom"),
        )

        def _apply_custom(_e: ft.ControlEvent) -> None:
            s_val, s_err = validate_iso_date(start_field.value)
            e_val, e_err = validate_iso_date(end_field.value)
            if s_err or s_val is None:
                self.ctx.show_toast(f"Start date: {s_err}", kind="error")
                return
            if e_err or e_val is None:
                self.ctx.show_toast(f"End date: {e_err}", kind="error")
                return
            if s_val > e_val:
                self.ctx.show_toast("Start date cannot be after end date.", kind="error")
                return
            self.custom_start = s_val
            self.custom_end = e_val
            self.preset = "custom"
            self.ctx.refresh_app()

        range_card = surface_card(
            palette=pal,
            padding=14,
            content=ft.ResponsiveRow(
                spacing=10,
                run_spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(col={"xs": 12, "md": 4}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[preset_dd]),
                    ft.Column(col={"xs": 12, "sm": 6, "md": 3}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[start_field]),
                    ft.Column(col={"xs": 12, "sm": 6, "md": 3}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[end_field]),
                    ft.Column(
                        col={"xs": 12, "md": 2},
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                        tight=True,
                        controls=[
                            ft.FilledButton(
                                content="Apply",
                                height=42,
                                disabled=(self.preset != "custom"),
                                on_click=_apply_custom,
                                style=primary_button_style(pal),
                            )
                        ],
                    ),
                ],
            ),
        )

        # --- KPI strip ---
        net_color = pal.income_color if report.net_paise >= 0 else pal.expense_color
        kpi_grid = ft.ResponsiveRow(
            spacing=14,
            run_spacing=14,
            controls=[
                kpi_card(
                    palette=pal,
                    title="Period Income",
                    value=self.ctx.money(report.total_income_paise),
                    caption=f"{report.start_date} – {report.end_date}",
                    icon=ft.Icons.TRENDING_UP_ROUNDED,
                    icon_color=pal.income_color,
                    icon_bg=pal.income_soft,
                ),
                kpi_card(
                    palette=pal,
                    title="Period Expenses",
                    value=self.ctx.money(report.total_expense_paise),
                    caption=f"{report.days_in_period} day(s)",
                    icon=ft.Icons.TRENDING_DOWN_ROUNDED,
                    icon_color=pal.expense_color,
                    icon_bg=pal.expense_soft,
                ),
                kpi_card(
                    palette=pal,
                    title="Net Savings",
                    value=self.ctx.money(report.net_paise),
                    caption="Income minus expenses",
                    icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                    icon_color=net_color,
                    icon_bg=pal.bg_subtle,
                    value_color=net_color,
                ),
                kpi_card(
                    palette=pal,
                    title="Avg Daily Spend",
                    value=self.ctx.money(report.average_daily_expense_paise),
                    caption="Exact daily average",
                    icon=ft.Icons.CALENDAR_TODAY_OUTLINED,
                    icon_color=pal.accent_blue,
                    icon_bg=pal.accent_blue_soft,
                ),
            ],
        )

        # --- Charts ---
        charts_top = ft.ResponsiveRow(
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
                                "Income vs Expenses",
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                            income_vs_expense_chart(
                                palette=pal,
                                income_paise=report.total_income_paise,
                                expense_paise=report.total_expense_paise,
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
                                "Monthly Income & Expense Trend",
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                            monthly_trend_chart(
                                palette=pal,
                                points=report.monthly_comparison,
                                format_money=self.ctx.money,
                                show_income=True,
                            ),
                        ],
                    ),
                ),
            ],
        )

        # --- Highest spending categories table ---
        if report.category_breakdown:
            top_rows: list[ft.Control] = []
            for rank, item in enumerate(report.category_breakdown[:5], start=1):
                top_rows.append(
                    ft.Row(
                        spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(
                                f"#{rank}",
                                size=13,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_muted,
                                width=28,
                            ),
                            ft.Icon(
                                resolve_icon(item.category_icon),
                                color=item.category_color,
                                size=20,
                            ),
                            ft.Column(
                                expand=True,
                                spacing=1,
                                tight=True,
                                controls=[
                                    ft.Text(
                                        item.category_name,
                                        size=14,
                                        weight=ft.FontWeight.W_600,
                                        color=pal.text_primary,
                                    ),
                                    ft.Text(
                                        f"{item.count} transaction(s) · {item.percent}% of spend",
                                        size=12,
                                        color=pal.text_muted,
                                    ),
                                ],
                            ),
                            ft.Text(
                                self.ctx.money(item.total_paise),
                                size=14,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                        ],
                    )
                )
            top_content: ft.Control = ft.Column(spacing=12, tight=True, controls=top_rows)
        else:
            top_content = empty_state(
                palette=pal,
                icon=ft.Icons.CATEGORY_OUTLINED,
                title="No spending in this period",
                subtitle="Top categories will appear here once expenses are recorded.",
            )

        charts_bottom = ft.ResponsiveRow(
            spacing=14,
            run_spacing=14,
            controls=[
                surface_card(
                    palette=pal,
                    col={"xs": 12, "md": 7},
                    content=ft.Column(
                        spacing=14,
                        tight=True,
                        controls=[
                            ft.Text(
                                "Expense Distribution by Category",
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                            category_breakdown_chart(
                                palette=pal,
                                items=report.category_breakdown,
                                format_money=self.ctx.money,
                                max_items=10,
                            ),
                        ],
                    ),
                ),
                surface_card(
                    palette=pal,
                    col={"xs": 12, "md": 5},
                    content=ft.Column(
                        spacing=14,
                        tight=True,
                        controls=[
                            ft.Text(
                                "Highest Spending Categories",
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                            top_content,
                        ],
                    ),
                ),
            ],
        )

        return ft.Column(
            spacing=18,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[header, range_card, kpi_grid, charts_top, charts_bottom],
        )
