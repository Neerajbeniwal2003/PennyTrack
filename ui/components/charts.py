"""Pure-Flet responsive financial charts (zero extra dependencies).

Flet 1.2.1 core does not bundle `BarChart`/`PieChart`, so these charts are
built directly from standard Flet layout primitives (`Container`, `Row`,
`Column`, `ProgressBar`). They work identically on Android, Desktop, and Web
and calculate bar proportions with integer paise values.
"""

from typing import Callable

import flet as ft

from services.analytics_service import CategoryBreakdownItem, MonthlyComparisonPoint
from ui.components.cards import empty_state
from ui.theme import Palette


def income_vs_expense_chart(
    palette: Palette,
    income_paise: int,
    expense_paise: int,
    format_money: Callable[[int], str],
) -> ft.Control:
    """Horizontal comparison bars showing income versus expenses."""
    if income_paise == 0 and expense_paise == 0:
        return empty_state(
            palette=palette,
            icon=ft.Icons.INSERT_CHART_OUTLINED,
            title="No cash flow data yet",
            subtitle="Add income or expenses to compare them here.",
        )

    peak = max(income_paise, expense_paise, 1)

    def _bar_row(label: str, amount_paise: int, color: str) -> ft.Column:
        ratio = amount_paise / peak
        return ft.Column(
            spacing=6,
            tight=True,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(
                            label,
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=palette.text_secondary,
                        ),
                        ft.Text(
                            format_money(amount_paise),
                            size=13,
                            weight=ft.FontWeight.BOLD,
                            color=color,
                        ),
                    ],
                ),
                ft.ProgressBar(
                    value=ratio,
                    bar_height=12,
                    color=color,
                    bgcolor=palette.bg_subtle,
                    border_radius=ft.BorderRadius.all(6),
                ),
            ],
        )

    net_paise = income_paise - expense_paise
    net_color = palette.income_color if net_paise >= 0 else palette.expense_color

    return ft.Column(
        spacing=16,
        tight=True,
        controls=[
            _bar_row("Income", income_paise, palette.income_color),
            _bar_row("Expenses", expense_paise, palette.expense_color),
            ft.Divider(height=1, color=palette.border_subtle),
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text(
                        "Net Cash Flow",
                        size=13,
                        weight=ft.FontWeight.W_600,
                        color=palette.text_secondary,
                    ),
                    ft.Text(
                        format_money(net_paise),
                        size=14,
                        weight=ft.FontWeight.BOLD,
                        color=net_color,
                    ),
                ],
            ),
        ],
    )


def category_breakdown_chart(
    palette: Palette,
    items: list[CategoryBreakdownItem],
    format_money: Callable[[int], str],
    max_items: int = 8,
) -> ft.Control:
    """Clean horizontal stacked-bar breakdown of spending by category."""
    if not items:
        return empty_state(
            palette=palette,
            icon=ft.Icons.PIE_CHART_OUTLINE_ROUNDED,
            title="No expenses for this period",
            subtitle="Category distribution will appear once expenses are added.",
        )

    total_paise = sum(item.total_paise for item in items) or 1
    shown = items[:max_items]

    # Single proportional strip showing relative share visually.
    # Scale flex weights to 1..100 so very large rupee totals never overflow 32-bit flex limits.
    strip_segments: list[ft.Control] = []
    for item in shown:
        weight = max(item.percent, 1)
        strip_segments.append(
            ft.Container(
                expand=weight,
                height=12,
                bgcolor=item.category_color,
                tooltip=f"{item.category_name}: {format_money(item.total_paise)} ({item.percent}%)",
            )
        )

    rows: list[ft.Control] = [
        ft.Container(
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            border_radius=ft.BorderRadius.all(6),
            content=ft.Row(spacing=2, controls=strip_segments),
        )
    ]

    for item in shown:
        rows.append(
            ft.Column(
                spacing=4,
                tight=True,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Row(
                                spacing=8,
                                expand=True,
                                controls=[
                                    ft.Container(
                                        width=10,
                                        height=10,
                                        border_radius=ft.BorderRadius.all(5),
                                        bgcolor=item.category_color,
                                    ),
                                    ft.Text(
                                        item.category_name,
                                        size=13,
                                        weight=ft.FontWeight.W_500,
                                        color=palette.text_primary,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                        max_lines=1,
                                        expand=True,
                                    ),
                                ],
                            ),
                            ft.Text(
                                f"{format_money(item.total_paise)} · {item.percent}%",
                                size=12,
                                weight=ft.FontWeight.W_600,
                                color=palette.text_secondary,
                            ),
                        ],
                    ),
                    ft.ProgressBar(
                        value=item.total_paise / total_paise,
                        bar_height=6,
                        color=item.category_color,
                        bgcolor=palette.bg_subtle,
                        border_radius=ft.BorderRadius.all(4),
                    ),
                ],
            )
        )

    return ft.Column(spacing=12, tight=True, controls=rows)


def monthly_trend_chart(
    palette: Palette,
    points: list[MonthlyComparisonPoint],
    format_money: Callable[[int], str],
    show_income: bool = True,
) -> ft.Control:
    """Responsive vertical bar chart showing monthly spending (and optional income)."""
    if not points or all(p.expense_paise == 0 and p.income_paise == 0 for p in points):
        return empty_state(
            palette=palette,
            icon=ft.Icons.ANALYTICS_OUTLINED,
            title="No monthly trend yet",
            subtitle="Record transactions across months to see your spending pattern.",
        )

    max_value = max(
        [
            max(p.expense_paise, p.income_paise if show_income else 0)
            for p in points
        ]
        or [1]
    )
    if max_value <= 0:
        max_value = 1

    chart_height = 140
    columns: list[ft.Control] = []

    for point in points:
        exp_h = int((point.expense_paise / max_value) * chart_height) if point.expense_paise > 0 else 4
        inc_h = int((point.income_paise / max_value) * chart_height) if point.income_paise > 0 else 4
        short_label = point.label.split(" ")[0]

        bars: list[ft.Control] = []
        if show_income:
            bars.append(
                ft.Container(
                    width=14,
                    height=max(inc_h, 4),
                    bgcolor=palette.income_color if point.income_paise > 0 else palette.bg_subtle,
                    border_radius=ft.BorderRadius.only(top_left=4, top_right=4),
                    tooltip=f"{point.label} Income: {format_money(point.income_paise)}",
                )
            )
        bars.append(
            ft.Container(
                width=14 if show_income else 24,
                height=max(exp_h, 4),
                bgcolor=palette.accent_blue if point.expense_paise > 0 else palette.bg_subtle,
                border_radius=ft.BorderRadius.only(top_left=4, top_right=4),
                tooltip=f"{point.label} Expenses: {format_money(point.expense_paise)}",
            )
        )

        columns.append(
            ft.Column(
                expand=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=6,
                tight=True,
                controls=[
                    ft.Container(
                        height=chart_height,
                        alignment=ft.Alignment.BOTTOM_CENTER,
                        content=ft.Row(
                            spacing=4,
                            alignment=ft.MainAxisAlignment.CENTER,
                            vertical_alignment=ft.CrossAxisAlignment.END,
                            controls=bars,
                        ),
                    ),
                    ft.Text(
                        short_label,
                        size=11,
                        weight=ft.FontWeight.W_500,
                        color=palette.text_muted,
                    ),
                ],
            )
        )

    legend_items: list[ft.Control] = []
    if show_income:
        legend_items.append(
            ft.Row(
                spacing=6,
                controls=[
                    ft.Container(
                        width=10,
                        height=10,
                        bgcolor=palette.income_color,
                        border_radius=ft.BorderRadius.all(3),
                    ),
                    ft.Text("Income", size=12, color=palette.text_secondary),
                ],
            )
        )
    legend_items.append(
        ft.Row(
            spacing=6,
            controls=[
                ft.Container(
                    width=10,
                    height=10,
                    bgcolor=palette.accent_blue,
                    border_radius=ft.BorderRadius.all(3),
                ),
                ft.Text("Expenses", size=12, color=palette.text_secondary),
            ],
        )
    )

    return ft.Column(
        spacing=12,
        tight=True,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.END,
                spacing=14,
                controls=legend_items,
            ),
            ft.Row(
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.END,
                controls=columns,
            ),
        ],
    )
