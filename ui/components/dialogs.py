"""Modal dialogs for creating/editing expenses, income, budgets, categories, and confirmations.

Responsive mobile design notes:
- Uses `AlertDialog(scrollable=True)` instead of a nested scrollable `Column`
  so Android shrinks/scrolls the dialog cleanly when the soft keyboard opens.
- Computes content width from the current `page.width` (capped at 420px) so
  dialogs never exceed narrow 360px phones or leave excess empty space.
- Uses compact `dense=True` inputs with short single-line labels and helper
  hints so Date, Payment Method, and Description never wrap awkwardly.
"""

from datetime import date, datetime
from typing import Callable, Optional

import flet as ft

from constants import (
    CATEGORY_COLOR_OPTIONS,
    MOBILE_BREAKPOINT,
    PAYMENT_METHODS,
)
from models.budget import Budget
from models.category import ExpenseCategory
from models.expense import Expense
from models.income import Income
from money import PAISE_PER_RUPEE
from ui.components.feedback import FeedbackBanner
from ui.context import AppContext
from ui.theme import CATEGORY_ICON_OPTIONS, input_border, primary_button_style


# ---------------------------------------------------------------------------
# Responsive dialog layout helpers
# ---------------------------------------------------------------------------


def _is_mobile_page(page: ft.Page) -> bool:
    """Return True when the viewport is narrower than the mobile breakpoint."""
    width = getattr(page, "width", None)
    return bool(width and width > 0 and width < MOBILE_BREAKPOINT)


def _dialog_width(page: ft.Page, max_width: int = 420) -> int:
    """Compute a comfortable dialog content width for the active screen."""
    width = getattr(page, "width", None)
    if width and width > 0:
        # Leave room for inset_padding (16*2) + content_padding (16*2) + border.
        available = int(width) - 68
        return max(260, min(available, max_width))
    return max_width


def _field_padding() -> ft.Padding:
    """Compact internal padding shared by dialog TextField and Dropdown controls."""
    return ft.Padding.symmetric(horizontal=12, vertical=10)


def _build_dialog_frame(
    page: ft.Page,
    bgcolor: str,
    title: str,
    content_controls: list[ft.Control],
    actions: list[ft.Control],
    modal: bool = True,
    max_width: int = 420,
    spacing: int = 10,
) -> ft.AlertDialog:
    """Create a compact, scrollable, keyboard-friendly AlertDialog."""
    mobile = _is_mobile_page(page)
    h_inset = 16 if mobile else 28
    v_inset = 14 if mobile else 24

    return ft.AlertDialog(
        modal=modal,
        scrollable=True,
        bgcolor=bgcolor,
        inset_padding=ft.Padding.symmetric(horizontal=h_inset, vertical=v_inset),
        title_padding=ft.Padding.only(left=20, right=20, top=16, bottom=6),
        content_padding=ft.Padding.symmetric(horizontal=16, vertical=8),
        actions_padding=ft.Padding.only(left=16, right=16, top=6, bottom=12),
        title=ft.Text(
            title,
            size=18,
            weight=ft.FontWeight.BOLD,
        ),
        content=ft.Container(
            width=_dialog_width(page, max_width=max_width),
            content=ft.Column(
                tight=True,
                spacing=spacing,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=content_controls,
            ),
        ),
        actions=actions,
        actions_alignment=ft.MainAxisAlignment.END,
    )


def _paise_to_input_str(amount_paise: int) -> str:
    """Convert integer paise to editable plain rupee string (e.g., 1999 -> '19.99')."""
    rupees, paise = divmod(amount_paise, PAISE_PER_RUPEE)
    return f"{rupees}.{paise:02d}"


def _open_date_picker(
    page: ft.Page,
    current_iso: str,
    on_picked: Callable[[str], None],
) -> None:
    """Open Flet 1.2.1 DatePicker and pass back ISO YYYY-MM-DD."""
    try:
        initial = date.fromisoformat(current_iso)
    except ValueError:
        initial = date.today()

    def _on_change(e: ft.ControlEvent) -> None:
        val = e.control.value
        if isinstance(val, datetime):
            on_picked(val.date().isoformat())
        elif isinstance(val, date):
            on_picked(val.isoformat())

    picker = ft.DatePicker(
        value=datetime(initial.year, initial.month, initial.day),
        first_date=datetime(2000, 1, 1),
        last_date=datetime(2100, 12, 31),
        on_change=_on_change,
    )
    page.show_dialog(picker)


def _build_date_row(
    page: ft.Page,
    date_field: ft.TextField,
) -> ft.Row:
    """Pair a compact ISO date input with a calendar picker button."""

    def _pick_date(_e: ft.ControlEvent) -> None:
        def _set_date(iso: str) -> None:
            date_field.value = iso
            page.update()

        _open_date_picker(page, date_field.value or date.today().isoformat(), _set_date)

    return ft.Row(
        spacing=4,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            date_field,
            ft.IconButton(
                icon=ft.Icons.CALENDAR_TODAY_OUTLINED,
                icon_size=20,
                tooltip="Pick date",
                on_click=_pick_date,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Confirmation dialog
# ---------------------------------------------------------------------------


def open_confirm_dialog(
    ctx: AppContext,
    title: str,
    message: str,
    confirm_label: str,
    on_confirm: Callable[[], None],
    destructive: bool = True,
) -> None:
    """Ask the user for explicit confirmation before destructive operations."""
    pal = ctx.palette

    def _cancel(_e: ft.ControlEvent) -> None:
        ctx.page.pop_dialog()

    def _confirm(_e: ft.ControlEvent) -> None:
        ctx.page.pop_dialog()
        on_confirm()

    confirm_bg = pal.error_color if destructive else pal.accent_blue
    dialog = _build_dialog_frame(
        page=ctx.page,
        bgcolor=pal.bg_card,
        title=title,
        max_width=380,
        content_controls=[
            ft.Text(message, size=14, color=pal.text_secondary),
        ],
        actions=[
            ft.TextButton(content="Cancel", on_click=_cancel),
            ft.FilledButton(
                content=confirm_label,
                on_click=_confirm,
                style=ft.ButtonStyle(
                    bgcolor=confirm_bg,
                    color=ft.Colors.WHITE,
                    shape=ft.RoundedRectangleBorder(radius=ft.BorderRadius.all(10)),
                ),
            ),
        ],
    )
    ctx.page.show_dialog(dialog)


# ---------------------------------------------------------------------------
# Add / Edit Expense dialog
# ---------------------------------------------------------------------------


def open_expense_dialog(
    ctx: AppContext,
    expense: Optional[Expense] = None,
    on_saved: Optional[Callable[[], None]] = None,
) -> None:
    """Open compact, keyboard-safe modal form to add or edit an expense."""
    pal = ctx.palette
    mobile = _is_mobile_page(ctx.page)
    is_edit = expense is not None
    categories = ctx.expense_service.list_categories()
    border = input_border(pal)
    pad = _field_padding()
    banner = FeedbackBanner(pal)

    default_cat_name = ctx.settings_service.get_default_category_name()
    initial_cat_id: Optional[str] = None
    if expense is not None:
        initial_cat_id = str(expense.category_id)
    else:
        for cat in categories:
            if cat.name.lower() == default_cat_name.lower():
                initial_cat_id = str(cat.id)
                break
        if initial_cat_id is None and categories:
            initial_cat_id = str(categories[0].id)

    amount_field = ft.TextField(
        label="Amount",
        hint_text="0.00",
        value=_paise_to_input_str(expense.amount_paise) if expense else "",
        prefix_icon=ft.Icons.PAYMENTS_OUTLINED,
        keyboard_type=ft.KeyboardType.NUMBER,
        input_filter=ft.InputFilter(regex_string=r"^\d*\.?\d{0,2}$", allow=True),
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
        # Avoid popping the keyboard immediately on narrow Android screens.
        autofocus=not mobile,
    )
    category_dropdown = ft.Dropdown(
        label="Category",
        hint_text="Select category",
        value=initial_cat_id,
        options=[ft.DropdownOption(key=str(c.id), text=c.name) for c in categories],
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
    )
    date_field = ft.TextField(
        label="Date",
        hint_text="YYYY-MM-DD",
        value=expense.transaction_date if expense else date.today().isoformat(),
        keyboard_type=ft.KeyboardType.DATETIME,
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
        expand=True,
    )
    payment_dropdown = ft.Dropdown(
        label="Payment Method",
        hint_text="Optional",
        value=expense.payment_method if (expense and expense.payment_method) else "",
        options=[ft.DropdownOption(key="", text="Not specified")]
        + [ft.DropdownOption(key=m, text=m) for m in PAYMENT_METHODS],
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
    )
    description_field = ft.TextField(
        label="Description",
        hint_text="Optional note (e.g. Lunch)",
        value=expense.description if expense else "",
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
    )

    def _save(_e: ft.ControlEvent) -> None:
        try:
            cat_id = int(category_dropdown.value) if category_dropdown.value else None
            if is_edit and expense is not None:
                saved = ctx.expense_service.update_expense(
                    expense_id=expense.id,
                    amount_raw=amount_field.value,
                    category_id=cat_id,
                    description_raw=description_field.value,
                    transaction_date=date_field.value,
                    payment_method=payment_dropdown.value or "",
                )
                msg = f"Updated expense: {ctx.money(saved.amount_paise)}"
            else:
                saved = ctx.expense_service.add_expense(
                    amount_raw=amount_field.value,
                    category_id=cat_id,
                    description_raw=description_field.value,
                    transaction_date=date_field.value,
                    payment_method=payment_dropdown.value or "",
                )
                msg = f"Added expense: {ctx.money(saved.amount_paise)} ({saved.category_name})"
        except ValueError as exc:
            banner.show_error(str(exc))
            ctx.page.update()
            return
        except Exception:
            banner.show_error("Could not save expense due to a database error.")
            ctx.page.update()
            return

        ctx.page.pop_dialog()
        ctx.show_toast(msg, kind="success")
        if on_saved:
            on_saved()
        ctx.refresh_app()

    dialog = _build_dialog_frame(
        page=ctx.page,
        bgcolor=pal.bg_card,
        title="Edit Expense" if is_edit else "Add Expense",
        content_controls=[
            amount_field,
            category_dropdown,
            _build_date_row(ctx.page, date_field),
            payment_dropdown,
            description_field,
            banner.container,
        ],
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda _e: ctx.page.pop_dialog()),
            ft.FilledButton(
                content="Save Changes" if is_edit else "Add Expense",
                icon=ft.Icons.ADD_ROUNDED if not is_edit else None,
                on_click=_save,
                style=primary_button_style(pal),
            ),
        ],
    )
    ctx.page.show_dialog(dialog)


# ---------------------------------------------------------------------------
# Add / Edit Income dialog
# ---------------------------------------------------------------------------


def open_income_dialog(
    ctx: AppContext,
    income: Optional[Income] = None,
    on_saved: Optional[Callable[[], None]] = None,
) -> None:
    """Open compact, keyboard-safe modal form to add or edit an income record."""
    pal = ctx.palette
    mobile = _is_mobile_page(ctx.page)
    is_edit = income is not None
    sources = ctx.income_service.list_sources()
    border = input_border(pal)
    pad = _field_padding()
    banner = FeedbackBanner(pal)

    initial_source_id: Optional[str] = None
    if income is not None:
        initial_source_id = str(income.source_id)
    elif sources:
        initial_source_id = str(sources[0].id)

    amount_field = ft.TextField(
        label="Amount",
        hint_text="0.00",
        value=_paise_to_input_str(income.amount_paise) if income else "",
        prefix_icon=ft.Icons.PAYMENTS_OUTLINED,
        keyboard_type=ft.KeyboardType.NUMBER,
        input_filter=ft.InputFilter(regex_string=r"^\d*\.?\d{0,2}$", allow=True),
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
        autofocus=not mobile,
    )
    source_dropdown = ft.Dropdown(
        label="Source",
        hint_text="Select source",
        value=initial_source_id,
        options=[ft.DropdownOption(key=str(s.id), text=s.name) for s in sources],
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
    )
    date_field = ft.TextField(
        label="Date",
        hint_text="YYYY-MM-DD",
        value=income.transaction_date if income else date.today().isoformat(),
        keyboard_type=ft.KeyboardType.DATETIME,
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
        expand=True,
    )
    description_field = ft.TextField(
        label="Description",
        hint_text="Optional note (e.g. Salary)",
        value=income.description if income else "",
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
    )

    def _save(_e: ft.ControlEvent) -> None:
        try:
            src_id = int(source_dropdown.value) if source_dropdown.value else None
            if is_edit and income is not None:
                saved = ctx.income_service.update_income(
                    income_id=income.id,
                    amount_raw=amount_field.value,
                    source_id=src_id,
                    description_raw=description_field.value,
                    transaction_date=date_field.value,
                )
                msg = f"Updated income: {ctx.money(saved.amount_paise)}"
            else:
                saved = ctx.income_service.add_income(
                    amount_raw=amount_field.value,
                    source_id=src_id,
                    description_raw=description_field.value,
                    transaction_date=date_field.value,
                )
                msg = f"Added income: {ctx.money(saved.amount_paise)} ({saved.source_name})"
        except ValueError as exc:
            banner.show_error(str(exc))
            ctx.page.update()
            return
        except Exception:
            banner.show_error("Could not save income due to a database error.")
            ctx.page.update()
            return

        ctx.page.pop_dialog()
        ctx.show_toast(msg, kind="success")
        if on_saved:
            on_saved()
        ctx.refresh_app()

    dialog = _build_dialog_frame(
        page=ctx.page,
        bgcolor=pal.bg_card,
        title="Edit Income" if is_edit else "Add Income",
        content_controls=[
            amount_field,
            source_dropdown,
            _build_date_row(ctx.page, date_field),
            description_field,
            banner.container,
        ],
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda _e: ctx.page.pop_dialog()),
            ft.FilledButton(
                content="Save Changes" if is_edit else "Add Income",
                icon=ft.Icons.ADD_ROUNDED if not is_edit else None,
                on_click=_save,
                style=ft.ButtonStyle(
                    bgcolor=pal.income_color,
                    color=ft.Colors.WHITE,
                    shape=ft.RoundedRectangleBorder(radius=ft.BorderRadius.all(12)),
                ),
            ),
        ],
    )
    ctx.page.show_dialog(dialog)


# ---------------------------------------------------------------------------
# Budget & Category dialogs
# ---------------------------------------------------------------------------


def open_budget_dialog(
    ctx: AppContext,
    month: int,
    year: int,
    budget: Optional[Budget] = None,
    on_saved: Optional[Callable[[], None]] = None,
) -> None:
    """Open modal dialog to create or edit a monthly total or category budget."""
    pal = ctx.palette
    mobile = _is_mobile_page(ctx.page)
    is_edit = budget is not None
    categories = ctx.expense_service.list_categories()
    border = input_border(pal)
    pad = _field_padding()
    banner = FeedbackBanner(pal)

    scope_dropdown = ft.Dropdown(
        label="Budget Scope",
        value="" if (budget is None or budget.category_id is None) else str(budget.category_id),
        disabled=is_edit,
        options=[ft.DropdownOption(key="", text="Total Monthly Budget")]
        + [ft.DropdownOption(key=str(c.id), text=c.name) for c in categories],
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
    )
    amount_field = ft.TextField(
        label="Spending Limit",
        hint_text="0.00",
        value=_paise_to_input_str(budget.amount_paise) if budget else "",
        prefix_icon=ft.Icons.PAYMENTS_OUTLINED,
        keyboard_type=ft.KeyboardType.NUMBER,
        input_filter=ft.InputFilter(regex_string=r"^\d*\.?\d{0,2}$", allow=True),
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
        autofocus=not mobile,
    )

    def _save(_e: ft.ControlEvent) -> None:
        try:
            if is_edit and budget is not None:
                ctx.budget_service.update_budget(budget.id, amount_field.value)
                msg = "Budget updated."
            else:
                cat_id = int(scope_dropdown.value) if scope_dropdown.value else None
                ctx.budget_service.create_budget(
                    month=month,
                    year=year,
                    amount_raw=amount_field.value,
                    category_id=cat_id,
                )
                msg = "Budget created."
        except ValueError as exc:
            banner.show_error(str(exc))
            ctx.page.update()
            return
        except Exception:
            banner.show_error("Could not save budget due to a database error.")
            ctx.page.update()
            return

        ctx.page.pop_dialog()
        ctx.show_toast(msg, kind="success")
        if on_saved:
            on_saved()
        ctx.refresh_app()

    dialog = _build_dialog_frame(
        page=ctx.page,
        bgcolor=pal.bg_card,
        title=f"{'Edit' if is_edit else 'Create'} Budget ({month:02d}/{year})",
        max_width=400,
        content_controls=[scope_dropdown, amount_field, banner.container],
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda _e: ctx.page.pop_dialog()),
            ft.FilledButton(
                content="Save Budget",
                on_click=_save,
                style=primary_button_style(pal),
            ),
        ],
    )
    ctx.page.show_dialog(dialog)


def open_category_dialog(
    ctx: AppContext,
    category: Optional[ExpenseCategory] = None,
    on_saved: Optional[Callable[[], None]] = None,
) -> None:
    """Open modal dialog to create or edit a custom expense category."""
    pal = ctx.palette
    mobile = _is_mobile_page(ctx.page)
    is_edit = category is not None
    border = input_border(pal)
    pad = _field_padding()
    banner = FeedbackBanner(pal)

    name_field = ft.TextField(
        label="Category Name",
        hint_text="e.g. Subscriptions",
        value=category.name if category else "",
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
        autofocus=not mobile,
    )
    icon_dropdown = ft.Dropdown(
        label="Icon",
        value=category.icon if category else "category",
        options=[ft.DropdownOption(key=k, text=label) for k, label in CATEGORY_ICON_OPTIONS],
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
    )
    color_dropdown = ft.Dropdown(
        label="Color",
        value=category.color if category else CATEGORY_COLOR_OPTIONS[0],
        options=[ft.DropdownOption(key=c, text=c) for c in CATEGORY_COLOR_OPTIONS],
        border=border,
        dense=True,
        text_size=14,
        content_padding=pad,
    )

    def _save(_e: ft.ControlEvent) -> None:
        try:
            if is_edit and category is not None:
                ctx.expense_service.update_category(
                    category.id,
                    name_field.value or "",
                    icon_dropdown.value or "category",
                    color_dropdown.value or CATEGORY_COLOR_OPTIONS[0],
                )
                msg = "Category updated."
            else:
                ctx.expense_service.create_category(
                    name_field.value or "",
                    icon_dropdown.value or "category",
                    color_dropdown.value or CATEGORY_COLOR_OPTIONS[0],
                )
                msg = "Category created."
        except ValueError as exc:
            banner.show_error(str(exc))
            ctx.page.update()
            return
        except Exception:
            banner.show_error("Could not save category.")
            ctx.page.update()
            return

        ctx.page.pop_dialog()
        ctx.show_toast(msg, kind="success")
        if on_saved:
            on_saved()
        ctx.refresh_app()

    dialog = _build_dialog_frame(
        page=ctx.page,
        bgcolor=pal.bg_card,
        title="Edit Category" if is_edit else "New Expense Category",
        max_width=380,
        content_controls=[name_field, icon_dropdown, color_dropdown, banner.container],
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda _e: ctx.page.pop_dialog()),
            ft.FilledButton(
                content="Save",
                on_click=_save,
                style=primary_button_style(pal),
            ),
        ],
    )
    ctx.page.show_dialog(dialog)


# ---------------------------------------------------------------------------
# Transaction detail dialog
# ---------------------------------------------------------------------------


def open_transaction_detail_dialog(
    ctx: AppContext,
    record_id: int,
    is_expense: bool,
) -> None:
    """Display full read-only details of a transaction with Edit/Delete actions."""
    pal = ctx.palette
    if is_expense:
        item = ctx.expense_service.get_expense(record_id)
        if item is None:
            ctx.show_toast("Expense no longer exists.", kind="error")
            return
        rows = [
            ("Type", "Expense"),
            ("Amount", ctx.money(item.amount_paise)),
            ("Category", item.category_name),
            ("Date", item.transaction_date),
            ("Payment", item.payment_method or "Not specified"),
            ("Description", item.description or "—"),
            ("Created", item.created_at),
            ("Updated", item.updated_at),
        ]

        def _edit(_e: ft.ControlEvent) -> None:
            ctx.page.pop_dialog()
            open_expense_dialog(ctx, expense=item)

        def _delete(_e: ft.ControlEvent) -> None:
            ctx.page.pop_dialog()

            def _do_delete() -> None:
                try:
                    ctx.expense_service.delete_expense(item.id)
                    ctx.show_toast("Expense deleted.", kind="info")
                except Exception:
                    ctx.show_toast("Could not delete expense.", kind="error")
                ctx.refresh_app()

            open_confirm_dialog(
                ctx,
                title="Delete Expense?",
                message=f"Permanently delete {ctx.money(item.amount_paise)} ({item.category_name})?",
                confirm_label="Delete",
                on_confirm=_do_delete,
            )
    else:
        item_inc = ctx.income_service.get_income(record_id)
        if item_inc is None:
            ctx.show_toast("Income entry no longer exists.", kind="error")
            return
        rows = [
            ("Type", "Income"),
            ("Amount", ctx.money(item_inc.amount_paise)),
            ("Source", item_inc.source_name),
            ("Date", item_inc.transaction_date),
            ("Description", item_inc.description or "—"),
            ("Created", item_inc.created_at),
            ("Updated", item_inc.updated_at),
        ]

        def _edit(_e: ft.ControlEvent) -> None:
            ctx.page.pop_dialog()
            open_income_dialog(ctx, income=item_inc)

        def _delete(_e: ft.ControlEvent) -> None:
            ctx.page.pop_dialog()

            def _do_delete() -> None:
                try:
                    ctx.income_service.delete_income(item_inc.id)
                    ctx.show_toast("Income deleted.", kind="info")
                except Exception:
                    ctx.show_toast("Could not delete income entry.", kind="error")
                ctx.refresh_app()

            open_confirm_dialog(
                ctx,
                title="Delete Income?",
                message=f"Permanently delete {ctx.money(item_inc.amount_paise)} ({item_inc.source_name})?",
                confirm_label="Delete",
                on_confirm=_do_delete,
            )

    detail_controls = [
        ft.Row(
            spacing=12,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Text(k, size=13, color=pal.text_muted),
                ft.Text(
                    v,
                    size=13,
                    weight=ft.FontWeight.W_600,
                    color=pal.text_primary,
                    expand=True,
                    text_align=ft.TextAlign.END,
                ),
            ],
        )
        for k, v in rows
    ]

    dialog = _build_dialog_frame(
        page=ctx.page,
        bgcolor=pal.bg_card,
        title="Expense Details" if is_expense else "Income Details",
        modal=False,
        max_width=380,
        spacing=8,
        content_controls=detail_controls,
        actions=[
            ft.TextButton(content="Delete", on_click=_delete),
            ft.TextButton(content="Edit", on_click=_edit),
            ft.FilledButton(
                content="Close",
                on_click=lambda _e: ctx.page.pop_dialog(),
                style=primary_button_style(pal),
            ),
        ],
    )
    ctx.page.show_dialog(dialog)
