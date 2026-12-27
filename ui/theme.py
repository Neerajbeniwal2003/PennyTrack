"""Consistent light and dark design system for PennyTrack."""

from dataclasses import dataclass

import flet as ft

from constants import INPUT_RADIUS


@dataclass(frozen=True)
class Palette:
    """Color tokens used across every PennyTrack page and component."""

    is_dark: bool
    bg_page: str
    bg_card: str
    bg_subtle: str
    bg_nav: str
    border_subtle: str
    border_input: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent_blue: str
    accent_blue_dark: str
    accent_blue_soft: str
    income_color: str
    income_soft: str
    expense_color: str
    expense_soft: str
    warning_color: str
    warning_soft: str
    warning_border: str
    error_color: str
    error_soft: str
    error_border: str
    success_color: str
    success_soft: str
    success_border: str


LIGHT_PALETTE = Palette(
    is_dark=False,
    bg_page="#F4F6F9",
    bg_card="#FFFFFF",
    bg_subtle="#F1F5F9",
    bg_nav="#FFFFFF",
    border_subtle="#E2E8F0",
    border_input="#CBD5E1",
    text_primary="#0F172A",
    text_secondary="#475569",
    text_muted="#64748B",
    accent_blue="#2563EB",
    accent_blue_dark="#1D4ED8",
    accent_blue_soft="#EFF6FF",
    income_color="#15803D",
    income_soft="#ECFDF5",
    expense_color="#DC2626",
    expense_soft="#FEF2F2",
    warning_color="#B45309",
    warning_soft="#FFFBEB",
    warning_border="#FDE68A",
    error_color="#B91C1C",
    error_soft="#FEF2F2",
    error_border="#FECACA",
    success_color="#15803D",
    success_soft="#F0FDF4",
    success_border="#BBF7D0",
)

DARK_PALETTE = Palette(
    is_dark=True,
    bg_page="#0B1120",
    bg_card="#111827",
    bg_subtle="#1E293B",
    bg_nav="#0F172A",
    border_subtle="#1E293B",
    border_input="#334155",
    text_primary="#F8FAFC",
    text_secondary="#CBD5E1",
    text_muted="#94A3B8",
    accent_blue="#3B82F6",
    accent_blue_dark="#2563EB",
    accent_blue_soft="#172554",
    income_color="#4ADE80",
    income_soft="#052E16",
    expense_color="#F87171",
    expense_soft="#450A0A",
    warning_color="#FBBF24",
    warning_soft="#451A03",
    warning_border="#78350F",
    error_color="#FCA5A5",
    error_soft="#450A0A",
    error_border="#7F1D1D",
    success_color="#86EFAC",
    success_soft="#052E16",
    success_border="#166534",
)


def get_palette(theme_mode: str) -> Palette:
    """Return the active `Palette` for `'light'` or `'dark'` mode."""
    return DARK_PALETTE if theme_mode == "dark" else LIGHT_PALETTE


# Map category icon keys stored in SQLite to Flet 1.2.1 IconData values.
ICON_MAP: dict[str, ft.IconData] = {
    "restaurant": ft.Icons.RESTAURANT_OUTLINED,
    "directions_car": ft.Icons.DIRECTIONS_CAR_OUTLINED,
    "shopping_bag": ft.Icons.SHOPPING_BAG_OUTLINED,
    "bolt": ft.Icons.BOLT_OUTLINED,
    "movie": ft.Icons.MOVIE_OUTLINED,
    "local_hospital": ft.Icons.LOCAL_HOSPITAL_OUTLINED,
    "school": ft.Icons.SCHOOL_OUTLINED,
    "local_grocery_store": ft.Icons.LOCAL_GROCERY_STORE_OUTLINED,
    "flight": ft.Icons.FLIGHT_OUTLINED,
    "more_horiz": ft.Icons.MORE_HORIZ_ROUNDED,
    "trending_up": ft.Icons.TRENDING_UP_ROUNDED,
    "category": ft.Icons.CATEGORY_OUTLINED,
    "wallet": ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
    "credit_card": ft.Icons.CREDIT_CARD_OUTLINED,
    "payments": ft.Icons.PAYMENTS_OUTLINED,
}

CATEGORY_ICON_OPTIONS = [
    ("category", "General"),
    ("restaurant", "Food"),
    ("directions_car", "Transport"),
    ("shopping_bag", "Shopping"),
    ("bolt", "Bills"),
    ("movie", "Entertainment"),
    ("local_hospital", "Health"),
    ("school", "Education"),
    ("local_grocery_store", "Groceries"),
    ("flight", "Travel"),
    ("credit_card", "Card"),
    ("payments", "Payments"),
    ("more_horiz", "Other"),
]


def resolve_icon(icon_key: str) -> ft.IconData:
    """Safely look up a Flet IconData from a stored category icon key."""
    return ICON_MAP.get(icon_key, ft.Icons.CATEGORY_OUTLINED)


def card_shadow(palette: Palette) -> ft.BoxShadow:
    """Return a restrained, subtle elevation shadow matched to the active theme."""
    alpha = 0.25 if palette.is_dark else 0.045
    return ft.BoxShadow(
        spread_radius=0,
        blur_radius=16,
        color=ft.Colors.with_opacity(alpha, ft.Colors.BLACK),
        offset=ft.Offset(0, 4),
    )


def input_border(palette: Palette) -> dict[ft.ControlState, ft.InputBorder]:
    """Return Flet 1.2.1 state-aware borders for TextField and Dropdown."""
    return {
        ft.ControlState.DEFAULT: ft.OutlineInputBorder(
            border_radius=ft.BorderRadius.all(INPUT_RADIUS),
            side=ft.BorderSide(1, palette.border_input),
        ),
        ft.ControlState.FOCUSED: ft.OutlineInputBorder(
            border_radius=ft.BorderRadius.all(INPUT_RADIUS),
            side=ft.BorderSide(1.5, palette.accent_blue),
        ),
        ft.ControlState.ERROR: ft.OutlineInputBorder(
            border_radius=ft.BorderRadius.all(INPUT_RADIUS),
            side=ft.BorderSide(1.2, palette.error_color),
        ),
    }


def primary_button_style(palette: Palette) -> ft.ButtonStyle:
    """Return consistent styling for primary filled action buttons."""
    return ft.ButtonStyle(
        bgcolor={
            ft.ControlState.DEFAULT: palette.accent_blue,
            ft.ControlState.HOVERED: palette.accent_blue_dark,
        },
        color=ft.Colors.WHITE,
        shape=ft.RoundedRectangleBorder(radius=ft.BorderRadius.all(INPUT_RADIUS)),
        text_style=ft.TextStyle(size=14, weight=ft.FontWeight.W_600),
    )
