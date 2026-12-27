"""Dedicated Transaction History page with search, filters, sorting, and pagination."""

import calendar
from datetime import date
from typing import Optional

import flet as ft

from constants import TRANSACTIONS_PAGE_SIZE
from services.analytics_service import month_date_bounds
from ui.components.cards import empty_state, icon_badge, page_header, surface_card
from ui.components.dialogs import (
    open_confirm_dialog,
    open_expense_dialog,
    open_income_dialog,
    open_transaction_detail_dialog,
)
from ui.context import AppContext
from ui.theme import input_border, primary_button_style, resolve_icon
from validation import validate_iso_date


class TransactionsView:
    """Unified history for expenses and income with full filtering and CRUD."""

    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx
        self.search_text = ""
        self.tx_type = "all"  # "all", "expense", "income"
        self.category_filter: str = ""
        self.month_filter: str = ""  # "" or "YYYY-MM"
        self.start_date: str = ""
        self.end_date: str = ""
        self.sort = "date_desc"
        self.page_index = 0

    def _effective_dates(self) -> tuple[Optional[str], Optional[str]]:
        if self.start_date or self.end_date:
            s_ok, _ = validate_iso_date(self.start_date) if self.start_date else (None, None)
            e_ok, _ = validate_iso_date(self.end_date) if self.end_date else (None, None)
            return s_ok, e_ok
        if self.month_filter:
            year_s, month_s = self.month_filter.split("-")
            return month_date_bounds(int(year_s), int(month_s))
        return None, None

    def _month_options(self) -> list[ft.DropdownOption]:
        today = date.today()
        opts = [ft.DropdownOption(key="", text="All months")]
        total = today.year * 12 + (today.month - 1)
        for offset in range(12):
            val = total - offset
            y, m = val // 12, (val % 12) + 1
            opts.append(
                ft.DropdownOption(
                    key=f"{y:04d}-{m:02d}",
                    text=f"{calendar.month_abbr[m]} {y}",
                )
            )
        return opts

    def _clear_filters(self) -> None:
        self.search_text = ""
        self.tx_type = "all"
        self.category_filter = ""
        self.month_filter = ""
        self.start_date = ""
        self.end_date = ""
        self.sort = "date_desc"
        self.page_index = 0
        self.ctx.refresh_app()

    def build(self) -> ft.Column:
        pal = self.ctx.palette
        border = input_border(pal)
        categories = self.ctx.expense_service.list_categories()
        valid_cat_ids = {str(c.id) for c in categories}
        if self.category_filter and self.category_filter not in valid_cat_ids:
            self.category_filter = ""

        start_date, end_date = self._effective_dates()
        cat_id = int(self.category_filter) if self.category_filter else None
        offset = self.page_index * TRANSACTIONS_PAGE_SIZE

        records, total_count = self.ctx.analytics_service.list_transactions(
            search=self.search_text,
            tx_type=self.tx_type,
            category_id=cat_id,
            start_date=start_date,
            end_date=end_date,
            sort=self.sort,
            limit=TRANSACTIONS_PAGE_SIZE,
            offset=offset,
        )
        total_pages = max(1, (total_count + TRANSACTIONS_PAGE_SIZE - 1) // TRANSACTIONS_PAGE_SIZE)
        if self.page_index >= total_pages:
            self.page_index = total_pages - 1
            offset = self.page_index * TRANSACTIONS_PAGE_SIZE
            records, total_count = self.ctx.analytics_service.list_transactions(
                search=self.search_text,
                tx_type=self.tx_type,
                category_id=cat_id,
                start_date=start_date,
                end_date=end_date,
                sort=self.sort,
                limit=TRANSACTIONS_PAGE_SIZE,
                offset=offset,
            )

        header = page_header(
            palette=pal,
            title="Transactions",
            subtitle=f"{total_count} matching record(s) stored in SQLite.",
            actions=[
                ft.FilledButton(
                    content="Add Expense",
                    icon=ft.Icons.ADD_ROUNDED,
                    height=42,
                    on_click=lambda _e: open_expense_dialog(self.ctx),
                    style=primary_button_style(pal),
                ),
                ft.FilledButton(
                    content="Add Income",
                    icon=ft.Icons.TRENDING_UP_ROUNDED,
                    height=42,
                    on_click=lambda _e: open_income_dialog(self.ctx),
                    style=ft.ButtonStyle(
                        bgcolor=pal.income_color,
                        color=ft.Colors.WHITE,
                        shape=ft.RoundedRectangleBorder(radius=ft.BorderRadius.all(12)),
                    ),
                ),
            ],
        )

        # --- Filter controls ---
        filter_pad = ft.Padding.symmetric(horizontal=12, vertical=10)
        search_field = ft.TextField(
            label="Search",
            hint_text="Description or category",
            value=self.search_text,
            prefix_icon=ft.Icons.SEARCH_ROUNDED,
            border=border,
            dense=True,
            text_size=13,
            content_padding=filter_pad,
            on_submit=lambda e: self._set_search(e.control.value or ""),
        )
        type_dd = ft.Dropdown(
            label="Type",
            value=self.tx_type,
            options=[
                ft.DropdownOption(key="all", text="All"),
                ft.DropdownOption(key="expense", text="Expenses"),
                ft.DropdownOption(key="income", text="Income"),
            ],
            border=border,
            dense=True,
            text_size=13,
            content_padding=filter_pad,
            on_select=lambda e: self._set_type(e.control.value or "all"),
        )
        cat_dd = ft.Dropdown(
            label="Category",
            value=self.category_filter,
            options=[ft.DropdownOption(key="", text="All categories")]
            + [ft.DropdownOption(key=str(c.id), text=c.name) for c in categories],
            border=border,
            dense=True,
            text_size=13,
            content_padding=filter_pad,
            disabled=(self.tx_type == "income"),
            on_select=lambda e: self._set_category(e.control.value or ""),
        )
        month_dd = ft.Dropdown(
            label="Month",
            value=self.month_filter,
            options=self._month_options(),
            border=border,
            dense=True,
            text_size=13,
            content_padding=filter_pad,
            on_select=lambda e: self._set_month(e.control.value or ""),
        )
        sort_dd = ft.Dropdown(
            label="Sort",
            value=self.sort,
            options=[
                ft.DropdownOption(key="date_desc", text="Newest first"),
                ft.DropdownOption(key="date_asc", text="Oldest first"),
                ft.DropdownOption(key="amount_desc", text="Amount: high–low"),
                ft.DropdownOption(key="amount_asc", text="Amount: low–high"),
            ],
            border=border,
            dense=True,
            text_size=13,
            content_padding=filter_pad,
            on_select=lambda e: self._set_sort(e.control.value or "date_desc"),
        )
        start_field = ft.TextField(
            label="From Date",
            hint_text="YYYY-MM-DD",
            value=self.start_date,
            border=border,
            dense=True,
            text_size=13,
            content_padding=filter_pad,
        )
        end_field = ft.TextField(
            label="To Date",
            hint_text="YYYY-MM-DD",
            value=self.end_date,
            border=border,
            dense=True,
            text_size=13,
            content_padding=filter_pad,
        )

        def _apply_filters(_e: ft.ControlEvent) -> None:
            s_val = (start_field.value or "").strip()
            e_val = (end_field.value or "").strip()
            if s_val:
                _, err = validate_iso_date(s_val)
                if err:
                    self.ctx.show_toast(f"Start date: {err}", kind="error")
                    return
            if e_val:
                _, err = validate_iso_date(e_val)
                if err:
                    self.ctx.show_toast(f"End date: {err}", kind="error")
                    return
            if s_val and e_val and s_val > e_val:
                self.ctx.show_toast("Start date cannot be after end date.", kind="error")
                return
            self.search_text = (search_field.value or "").strip()
            self.start_date = s_val
            self.end_date = e_val
            if s_val or e_val:
                self.month_filter = ""
            self.page_index = 0
            self.ctx.refresh_app()

        # Stack filter dropdowns full-width on narrow phones so category, month,
        # and sort values never get clipped; show 2-up on sm and full row on md+.
        filters_card = surface_card(
            palette=pal,
            padding=14,
            content=ft.Column(
                spacing=10,
                tight=True,
                controls=[
                    ft.ResponsiveRow(
                        spacing=10,
                        run_spacing=10,
                        controls=[
                            ft.Column(col={"xs": 12, "md": 4}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[search_field]),
                            ft.Column(col={"xs": 12, "sm": 6, "md": 2}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[type_dd]),
                            ft.Column(col={"xs": 12, "sm": 6, "md": 2}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[cat_dd]),
                            ft.Column(col={"xs": 12, "sm": 6, "md": 2}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[month_dd]),
                            ft.Column(col={"xs": 12, "sm": 6, "md": 2}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[sort_dd]),
                        ],
                    ),
                    ft.ResponsiveRow(
                        spacing=10,
                        run_spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(col={"xs": 12, "sm": 6, "md": 3}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[start_field]),
                            ft.Column(col={"xs": 12, "sm": 6, "md": 3}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[end_field]),
                            ft.Row(
                                col={"xs": 12, "md": 6},
                                spacing=8,
                                wrap=True,
                                alignment=ft.MainAxisAlignment.END,
                                controls=[
                                    ft.OutlinedButton(
                                        content="Reset",
                                        icon=ft.Icons.CLEAR_ALL_ROUNDED,
                                        on_click=lambda _e: self._clear_filters(),
                                    ),
                                    ft.FilledButton(
                                        content="Apply Filters",
                                        icon=ft.Icons.FILTER_LIST_ROUNDED,
                                        on_click=_apply_filters,
                                        style=primary_button_style(pal),
                                    ),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
        )

        # --- Transaction list ---
        if records:
            rows: list[ft.Control] = []
            for idx, rec in enumerate(records):
                amount_prefix = "-" if rec.is_expense else "+"
                amount_color = pal.expense_color if rec.is_expense else pal.income_color
                meta = [rec.transaction_date, rec.transaction_type.capitalize()]
                if rec.payment_method:
                    meta.append(rec.payment_method)
                if rec.description:
                    meta.append(rec.description)

                def _open_detail(_e, r=rec):
                    open_transaction_detail_dialog(self.ctx, r.record_id, r.is_expense)

                def _edit(_e, r=rec):
                    if r.is_expense:
                        item = self.ctx.expense_service.get_expense(r.record_id)
                        if item:
                            open_expense_dialog(self.ctx, expense=item)
                    else:
                        item_inc = self.ctx.income_service.get_income(r.record_id)
                        if item_inc:
                            open_income_dialog(self.ctx, income=item_inc)

                def _delete(_e, r=rec):
                    kind_label = "Expense" if r.is_expense else "Income"
                    open_confirm_dialog(
                        self.ctx,
                        title=f"Delete {kind_label}?",
                        message=f"Delete {self.ctx.money(r.amount_paise)} ({r.label}) on {r.transaction_date}?",
                        confirm_label="Delete",
                        on_confirm=lambda rec=r: self._perform_delete(rec.record_id, rec.is_expense),
                    )

                rows.append(
                    ft.Container(
                        ink=True,
                        on_click=_open_detail,
                        padding=ft.Padding.symmetric(horizontal=6, vertical=10),
                        border_radius=ft.BorderRadius.all(10),
                        content=ft.Row(
                            spacing=8,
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
                                            " · ".join(meta),
                                            size=12,
                                            color=pal.text_muted,
                                            max_lines=1,
                                            overflow=ft.TextOverflow.ELLIPSIS,
                                        ),
                                    ],
                                ),
                                ft.Text(
                                    f"{amount_prefix}{self.ctx.money(rec.amount_paise)}",
                                    size=13,
                                    weight=ft.FontWeight.BOLD,
                                    color=amount_color,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.EDIT_OUTLINED,
                                    icon_size=17,
                                    padding=ft.Padding.all(4),
                                    tooltip="Edit",
                                    on_click=_edit,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                                    icon_size=17,
                                    padding=ft.Padding.all(4),
                                    icon_color=pal.expense_color,
                                    tooltip="Delete",
                                    on_click=_delete,
                                ),
                            ],
                        ),
                    )
                )
                if idx < len(records) - 1:
                    rows.append(ft.Divider(height=1, color=pal.border_subtle))

            pagination_bar = ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.OutlinedButton(
                        content="Prev",
                        icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
                        disabled=(self.page_index <= 0),
                        on_click=lambda _e: self._change_page(-1),
                    ),
                    ft.Text(
                        f"Page {self.page_index + 1} / {total_pages}",
                        size=12,
                        color=pal.text_secondary,
                        weight=ft.FontWeight.W_500,
                    ),
                    ft.OutlinedButton(
                        content="Next",
                        icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
                        disabled=(self.page_index >= total_pages - 1),
                        on_click=lambda _e: self._change_page(1),
                    ),
                ],
            )
            list_body: ft.Control = ft.Column(
                spacing=12,
                tight=True,
                controls=[
                    ft.Column(spacing=2, tight=True, controls=rows),
                    ft.Divider(height=1, color=pal.border_subtle),
                    pagination_bar,
                ],
            )
        else:
            list_body = empty_state(
                palette=pal,
                icon=ft.Icons.SEARCH_ROUNDED,
                title="No matching transactions",
                subtitle="Try clearing filters or add a new expense or income record.",
                action=ft.OutlinedButton(
                    content="Reset Filters",
                    on_click=lambda _e: self._clear_filters(),
                ),
            )

        list_card = surface_card(palette=pal, padding=16, content=list_body)

        return ft.Column(
            spacing=16,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[header, filters_card, list_card],
        )

    def _set_search(self, value: str) -> None:
        self.search_text = value.strip()
        self.page_index = 0
        self.ctx.refresh_app()

    def _set_type(self, value: str) -> None:
        self.tx_type = value
        if value == "income":
            self.category_filter = ""
        self.page_index = 0
        self.ctx.refresh_app()

    def _set_category(self, value: str) -> None:
        self.category_filter = value
        self.page_index = 0
        self.ctx.refresh_app()

    def _set_month(self, value: str) -> None:
        self.month_filter = value
        if value:
            self.start_date = ""
            self.end_date = ""
        self.page_index = 0
        self.ctx.refresh_app()

    def _set_sort(self, value: str) -> None:
        self.sort = value
        self.page_index = 0
        self.ctx.refresh_app()

    def _change_page(self, delta: int) -> None:
        self.page_index = max(0, self.page_index + delta)
        self.ctx.refresh_app()

    def _perform_delete(self, record_id: int, is_expense: bool) -> None:
        try:
            if is_expense:
                self.ctx.expense_service.delete_expense(record_id)
                self.ctx.show_toast("Expense deleted.", kind="info")
            else:
                self.ctx.income_service.delete_income(record_id)
                self.ctx.show_toast("Income deleted.", kind="info")
        except Exception:
            self.ctx.show_toast("Could not delete record.", kind="error")
        self.ctx.refresh_app()
