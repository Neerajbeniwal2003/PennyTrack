"""Reusable inline feedback banner component."""

import flet as ft

from constants import BANNER_RADIUS
from ui.theme import Palette


class FeedbackBanner:
    """Small inline alert banner for form validation errors and confirmations."""

    def __init__(self, palette: Palette) -> None:
        self.palette = palette
        self.icon = ft.Icon(ft.Icons.ERROR_OUTLINE, size=18, color=palette.error_color)
        self.text = ft.Text(
            value="",
            size=13,
            weight=ft.FontWeight.W_500,
            color=palette.error_color,
            expand=True,
        )
        self.container = ft.Container(
            visible=False,
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            border_radius=ft.BorderRadius.all(BANNER_RADIUS),
            bgcolor=palette.error_soft,
            border=ft.Border.all(1, palette.error_border),
            content=ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[self.icon, self.text],
            ),
        )

    def show_error(self, message: str) -> None:
        self.text.value = message
        self.text.color = self.palette.error_color
        self.icon.icon = ft.Icons.ERROR_OUTLINE
        self.icon.color = self.palette.error_color
        self.container.bgcolor = self.palette.error_soft
        self.container.border = ft.Border.all(1, self.palette.error_border)
        self.container.visible = True

    def show_success(self, message: str) -> None:
        self.text.value = message
        self.text.color = self.palette.success_color
        self.icon.icon = ft.Icons.CHECK_CIRCLE_OUTLINE
        self.icon.color = self.palette.success_color
        self.container.bgcolor = self.palette.success_soft
        self.container.border = ft.Border.all(1, self.palette.success_border)
        self.container.visible = True

    def hide(self) -> None:
        self.container.visible = False
