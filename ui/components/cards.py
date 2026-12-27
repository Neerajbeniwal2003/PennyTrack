"""Reusable surface cards, badges, KPI tiles, and empty states."""

from typing import Optional

import flet as ft

from constants import CARD_RADIUS
from ui.theme import Palette, card_shadow


def icon_badge(
    icon: ft.IconData,
    icon_color: str,
    bg_color: str,
    size: int = 42,
    icon_size: int = 20,
    radius: int = 12,
) -> ft.Container:
    """Rounded square icon container used in headers, lists, and cards."""
    return ft.Container(
        width=size,
        height=size,
        bgcolor=bg_color,
        border_radius=ft.BorderRadius.all(radius),
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(icon, color=icon_color, size=icon_size),
    )


def surface_card(
    palette: Palette,
    content: ft.Control,
    padding: int = 20,
    col: Optional[dict[str, int] | int] = None,
) -> ft.Container:
    """Clean rounded card with subtle border and elevation."""
    return ft.Container(
        col=col if col is not None else 12,
        bgcolor=palette.bg_card,
        padding=ft.Padding.all(padding),
        border_radius=ft.BorderRadius.all(CARD_RADIUS),
        border=ft.Border.all(1, palette.border_subtle),
        shadow=card_shadow(palette),
        content=content,
    )


def page_header(
    palette: Palette,
    title: str,
    subtitle: str,
    actions: Optional[list[ft.Control]] = None,
) -> ft.ResponsiveRow:
    """Responsive page header with title/subtitle and optional action buttons."""
    title_block = ft.Column(
        col={"xs": 12, "md": 7 if actions else 12},
        spacing=2,
        tight=True,
        controls=[
            ft.Text(
                title,
                size=24,
                weight=ft.FontWeight.BOLD,
                color=palette.text_primary,
            ),
            ft.Text(
                subtitle,
                size=13,
                color=palette.text_muted,
            ),
        ],
    )
    controls: list[ft.Control] = [title_block]
    if actions:
        controls.append(
            ft.Row(
                col={"xs": 12, "md": 5},
                spacing=8,
                wrap=True,
                alignment=ft.MainAxisAlignment.END,
                controls=actions,
            )
        )
    return ft.ResponsiveRow(
        spacing=12,
        run_spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=controls,
    )


def kpi_card(
    palette: Palette,
    title: str,
    value: str,
    caption: str,
    icon: ft.IconData,
    icon_color: str,
    icon_bg: str,
    value_color: Optional[str] = None,
    col: Optional[dict[str, int]] = None,
) -> ft.Container:
    """Compact metric card designed for responsive KPI grids."""
    return surface_card(
        palette=palette,
        padding=18,
        col=col or {"xs": 12, "sm": 6, "lg": 3},
        content=ft.Column(
            spacing=10,
            tight=True,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            title,
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=palette.text_secondary,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            expand=True,
                        ),
                        icon_badge(
                            icon=icon,
                            icon_color=icon_color,
                            bg_color=icon_bg,
                            size=36,
                            icon_size=18,
                            radius=10,
                        ),
                    ],
                ),
                ft.Text(
                    value,
                    size=24,
                    weight=ft.FontWeight.BOLD,
                    color=value_color or palette.text_primary,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    caption,
                    size=12,
                    color=palette.text_muted,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
        ),
    )


def empty_state(
    palette: Palette,
    icon: ft.IconData,
    title: str,
    subtitle: str,
    action: Optional[ft.Control] = None,
) -> ft.Container:
    """Polished empty state shown when no records match."""
    controls: list[ft.Control] = [
        icon_badge(
            icon=icon,
            icon_color=palette.accent_blue,
            bg_color=palette.accent_blue_soft,
            size=52,
            icon_size=26,
            radius=16,
        ),
        ft.Text(
            title,
            size=15,
            weight=ft.FontWeight.W_600,
            color=palette.text_primary,
            text_align=ft.TextAlign.CENTER,
        ),
        ft.Text(
            subtitle,
            size=13,
            color=palette.text_muted,
            text_align=ft.TextAlign.CENTER,
        ),
    ]
    if action is not None:
        controls.append(action)

    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=16, vertical=28),
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
            tight=True,
            controls=controls,
        ),
    )
