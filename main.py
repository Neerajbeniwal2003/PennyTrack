"""Application entry point and responsive navigation shell for PennyTrack.

Responsibilities kept strictly minimal:
1. Initialize logging and the persistent SQLite database (with migrations).
2. Construct repositories, services, and the shared `AppContext`.
3. Render a responsive shell:
   - Wide screens (Desktop/Web >= 780px): left `NavigationRail` + content pane.
   - Narrow screens (Android/Mobile < 780px): bottom `NavigationBar` + header.
4. Handle safe theme toggling (Light / Dark) and page navigation.
"""

from pathlib import Path
from typing import Optional

import flet as ft

from constants import (
    APP_TITLE,
    MAX_CONTENT_WIDTH,
    MOBILE_BREAKPOINT,
)
from database import DatabaseError, DatabaseManager, get_app_data_dir
from logging_config import configure_logging, get_logger
from repositories import (
    BudgetRepository,
    CategoryRepository,
    ExpenseRepository,
    IncomeRepository,
    SettingsRepository,
)
from services import (
    AnalyticsService,
    BudgetService,
    ExpenseService,
    ExportService,
    IncomeService,
    SettingsService,
)
from ui.analytics import AnalyticsView
from ui.budgets import BudgetsView
from ui.components.cards import icon_badge
from ui.context import AppContext
from ui.dashboard import DashboardView
from ui.settings import SettingsView
from ui.transactions import TransactionsView

logger = get_logger("main")

NAV_ITEMS = [
    ("Dashboard", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD_ROUNDED),
    ("Transactions", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG_ROUNDED),
    ("Budgets", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, ft.Icons.ACCOUNT_BALANCE_WALLET_ROUNDED),
    ("Analytics", ft.Icons.PIE_CHART_OUTLINE_ROUNDED, ft.Icons.PIE_CHART_ROUNDED),
    ("Settings", ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS_ROUNDED),
]


def _build_fatal_error_view(page: ft.Page, message: str) -> None:
    """Display a clean fallback screen if database startup fails."""
    page.title = APP_TITLE
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#F4F6F9"
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.add(
        ft.Container(
            width=420,
            padding=ft.Padding.all(24),
            bgcolor=ft.Colors.WHITE,
            border_radius=ft.BorderRadius.all(16),
            content=ft.Column(
                tight=True,
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.ERROR_OUTLINE, color="#B91C1C", size=40),
                    ft.Text("Unable to start PennyTrack", size=20, weight=ft.FontWeight.BOLD),
                    ft.Text(message, size=14, text_align=ft.TextAlign.CENTER, color="#475569"),
                ],
            ),
        )
    )


def create_app(page: ft.Page, db_path: Optional[Path | str] = None) -> AppContext:
    """Initialize services and mount the PennyTrack UI shell on `page`."""
    data_dir = get_app_data_dir() if db_path is None else Path(db_path).parent
    configure_logging(log_dir=data_dir / "logs")

    db = DatabaseManager(db_path=db_path)
    db.initialize()

    # Repositories (SQLite access)
    category_repo = CategoryRepository(db)
    expense_repo = ExpenseRepository(db)
    income_repo = IncomeRepository(db)
    budget_repo = BudgetRepository(db)
    settings_repo = SettingsRepository(db)

    # Services (business logic & exact integer paise math)
    expense_service = ExpenseService(expense_repo, category_repo)
    income_service = IncomeService(income_repo, category_repo)
    budget_service = BudgetService(budget_repo, expense_repo, category_repo)
    analytics_service = AnalyticsService(expense_repo, income_repo, budget_repo)
    export_service = ExportService(db, analytics_service)
    settings_service = SettingsService(settings_repo)

    # Flet 1.2.1 FilePicker registered as a page service.
    file_picker = ft.FilePicker()
    if hasattr(page, "services"):
        page.services.append(file_picker)

    # Shell state
    selected_index = 0
    views: dict[int, object] = {}

    def _is_mobile() -> bool:
        width = getattr(page, "width", None)
        if width is None or width <= 0:
            return False
        return width < MOBILE_BREAKPOINT

    # Forward-declared placeholders replaced right after AppContext creation.
    content_host = ft.Container(expand=True)
    shell_host = ft.Container(expand=True)

    def navigate_to(index: int) -> None:
        nonlocal selected_index
        if 0 <= index < len(NAV_ITEMS):
            selected_index = index
            render_shell()

    def apply_theme(mode: str) -> None:
        try:
            settings_service.set_theme_mode(mode)
        except ValueError as exc:
            ctx.show_toast(str(exc), kind="error")
            return
        render_shell()

    def refresh_app() -> None:
        render_shell()

    ctx = AppContext(
        page=page,
        db=db,
        expense_service=expense_service,
        income_service=income_service,
        budget_service=budget_service,
        analytics_service=analytics_service,
        export_service=export_service,
        settings_service=settings_service,
        file_picker=file_picker,
        navigate_to=navigate_to,
        refresh_app=refresh_app,
        apply_theme=apply_theme,
    )

    views[0] = DashboardView(ctx)
    views[1] = TransactionsView(ctx)
    views[2] = BudgetsView(ctx)
    views[3] = AnalyticsView(ctx)
    views[4] = SettingsView(ctx)

    def _build_current_page_body() -> ft.Control:
        view_obj = views[selected_index]
        return view_obj.build()

    def render_shell() -> None:
        pal = ctx.palette
        page.title = APP_TITLE
        page.theme_mode = ft.ThemeMode.DARK if pal.is_dark else ft.ThemeMode.LIGHT
        # Compact single-line bottom nav styling keeps labels like "Transactions"
        # readable on 360px Android screens without wrapping onto two lines.
        nav_bar_theme = ft.NavigationBarTheme(
            height=64,
            label_behavior=ft.NavigationBarLabelBehavior.ALWAYS_SHOW,
            label_padding=ft.Padding.symmetric(horizontal=0, vertical=0),
            label_text_style={
                ft.ControlState.DEFAULT: ft.TextStyle(
                    size=10,
                    weight=ft.FontWeight.W_500,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.ControlState.SELECTED: ft.TextStyle(
                    size=10,
                    weight=ft.FontWeight.W_600,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            },
        )
        page.theme = ft.Theme(
            color_scheme_seed=pal.accent_blue,
            navigation_bar_theme=nav_bar_theme,
        )
        page.bgcolor = pal.bg_page
        page.padding = ft.Padding.all(0)

        mobile = _is_mobile()
        inner_pad = (
            ft.Padding.symmetric(horizontal=14, vertical=16)
            if mobile
            else ft.Padding.symmetric(horizontal=28, vertical=24)
        )

        # Scrollable main content container centered at a readable max width.
        scrollable_body = ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    max_width=MAX_CONTENT_WIDTH,
                    padding=inner_pad,
                    content=_build_current_page_body(),
                )
            ],
        )

        if mobile:
            # Wrap the mobile header inside SafeArea with bg_nav so the Android
            # status bar / cutout area blends cleanly with the header surface
            # without overlapping the PennyTrack title or adding excess padding.
            # Bottom inset is left to Material 3's NavigationBar itself so we
            # avoid double-padding above the Android system navigation bar.
            mobile_header = ft.Container(
                bgcolor=pal.bg_nav,
                border=ft.Border.only(bottom=ft.BorderSide(1, pal.border_subtle)),
                content=ft.SafeArea(
                    avoid_intrusions_top=True,
                    avoid_intrusions_left=True,
                    avoid_intrusions_right=True,
                    avoid_intrusions_bottom=False,
                    content=ft.Container(
                        padding=ft.Padding.symmetric(horizontal=16, vertical=10),
                        content=ft.Row(
                            spacing=10,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                icon_badge(
                                    icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                                    icon_color=pal.accent_blue,
                                    bg_color=pal.accent_blue_soft,
                                    size=34,
                                    icon_size=18,
                                    radius=10,
                                ),
                                ft.Text(
                                    APP_TITLE,
                                    size=18,
                                    weight=ft.FontWeight.BOLD,
                                    color=pal.text_primary,
                                ),
                            ],
                        ),
                    ),
                ),
            )
            mobile_body = ft.SafeArea(
                expand=True,
                avoid_intrusions_top=False,
                avoid_intrusions_left=True,
                avoid_intrusions_right=True,
                avoid_intrusions_bottom=False,
                content=scrollable_body,
            )
            page.navigation_bar = ft.NavigationBar(
                selected_index=selected_index,
                bgcolor=pal.bg_nav,
                indicator_color=pal.accent_blue_soft,
                on_change=lambda e: navigate_to(e.control.selected_index),
                destinations=[
                    ft.NavigationBarDestination(
                        icon=icon,
                        selected_icon=selected_icon,
                        label=label,
                    )
                    for label, icon, selected_icon in NAV_ITEMS
                ],
            )
            shell_host.content = ft.Column(
                expand=True,
                spacing=0,
                controls=[mobile_header, mobile_body],
            )
        else:
            page.navigation_bar = None
            brand_header = ft.Container(
                padding=ft.Padding.only(top=18, bottom=16),
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=6,
                    tight=True,
                    controls=[
                        icon_badge(
                            icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                            icon_color=pal.accent_blue,
                            bg_color=pal.accent_blue_soft,
                            size=42,
                            icon_size=22,
                            radius=12,
                        ),
                        ft.Text(
                            APP_TITLE,
                            size=12,
                            weight=ft.FontWeight.BOLD,
                            color=pal.text_primary,
                        ),
                    ],
                ),
            )
            rail = ft.NavigationRail(
                selected_index=selected_index,
                label_type=ft.NavigationRailLabelType.ALL,
                min_width=88,
                bgcolor=pal.bg_nav,
                indicator_color=pal.accent_blue_soft,
                leading=brand_header,
                on_change=lambda e: navigate_to(e.control.selected_index),
                destinations=[
                    ft.NavigationRailDestination(
                        icon=icon,
                        selected_icon=selected_icon,
                        label=label,
                    )
                    for label, icon, selected_icon in NAV_ITEMS
                ],
            )
            content_host.content = scrollable_body
            shell_host.content = ft.Row(
                expand=True,
                spacing=0,
                controls=[
                    rail,
                    ft.VerticalDivider(width=1, color=pal.border_subtle),
                    content_host,
                ],
            )

        page.update()

    # Switch smoothly between desktop rail and mobile bottom bar on resize.
    last_mobile_state = {"mobile": _is_mobile()}

    def _on_resize(_e: ft.ControlEvent) -> None:
        now_mobile = _is_mobile()
        if now_mobile != last_mobile_state["mobile"]:
            last_mobile_state["mobile"] = now_mobile
            render_shell()

    page.on_resize = _on_resize

    # Comfortable default desktop dimensions (freely resizable down to mobile size).
    page.window.width = 1180
    page.window.height = 800
    page.window.min_width = 360
    page.window.min_height = 560

    page.add(shell_host)
    render_shell()
    return ctx


def main(page: ft.Page) -> None:
    """Flet application entry point."""
    try:
        create_app(page)
    except DatabaseError as exc:
        logger.exception("Fatal database error during startup")
        _build_fatal_error_view(page, str(exc))
    except Exception:
        logger.exception("Unexpected error during startup")
        _build_fatal_error_view(
            page,
            "An unexpected error occurred while starting PennyTrack. Check pennytrack.log for details.",
        )


if __name__ == "__main__":
    ft.run(main)
