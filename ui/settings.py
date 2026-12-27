"""Settings page: theme, currency display, categories, CSV export, backup/restore, app info."""

from pathlib import Path
import tempfile

import flet as ft

from constants import (
    APP_TITLE,
    APP_VERSION,
    SUPPORTED_CURRENCIES,
)
from database import CURRENT_SCHEMA_VERSION, DatabaseError
from ui.components.cards import page_header, surface_card
from ui.components.dialogs import open_category_dialog, open_confirm_dialog
from ui.context import AppContext
from ui.theme import input_border, primary_button_style, resolve_icon


class SettingsView:
    """Persisted user preferences, category management, export, and backup."""

    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx

    def _export_csv_quick(self, _e: ft.ControlEvent) -> None:
        try:
            path, count = self.ctx.export_service.export_transactions_csv()
            self.ctx.show_toast(
                f"Exported {count} transaction(s) to {path}",
                kind="success",
            )
        except DatabaseError as exc:
            self.ctx.show_toast(str(exc), kind="error")

    async def _export_csv_save_as(self, _e: ft.ControlEvent) -> None:
        try:
            csv_text, count = self.ctx.export_service.build_csv_text()
            selected = await self.ctx.file_picker.save_file(
                dialog_title="Export PennyTrack Transactions (CSV)",
                file_name="pennytrack_transactions.csv",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["csv"],
                src_bytes=csv_text.encode("utf-8-sig"),
            )
            if selected:
                self.ctx.show_toast(
                    f"Exported {count} transaction(s) to {selected}",
                    kind="success",
                )
        except Exception:
            self.ctx.show_toast("Save dialog unavailable; use Quick Export instead.", kind="warning")

    def _create_backup(self, _e: ft.ControlEvent) -> None:
        try:
            path = self.ctx.export_service.create_backup()
            self.ctx.show_toast(f"Backup saved to {path}", kind="success")
        except DatabaseError as exc:
            self.ctx.show_toast(str(exc), kind="error")

    async def _pick_and_restore_backup(self, _e: ft.ControlEvent) -> None:
        try:
            # Request bytes as well so restore works on Android scoped storage
            # (where `file.path` may be None for SAF-selected backup files).
            files = await self.ctx.file_picker.pick_files(
                dialog_title="Select PennyTrack Backup (.db)",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["db", "sqlite", "sqlite3"],
                allow_multiple=False,
                with_data=True,
            )
            if not files:
                return
            picked = files[0]
            if picked.path:
                self._confirm_restore(picked.path)
                return
            if picked.bytes:
                temp_copy = Path(tempfile.gettempdir()) / "pennytrack_pending_restore.db"
                temp_copy.write_bytes(picked.bytes)
                self._confirm_restore(str(temp_copy), cleanup_after=True)
                return
            self.ctx.show_toast("Could not access the selected file.", kind="error")
        except Exception:
            self.ctx.show_toast("File picker unavailable on this platform.", kind="warning")

    def _confirm_restore(self, path_str: str, cleanup_after: bool = False) -> None:
        if not path_str:
            self.ctx.show_toast("Please enter a backup file path.", kind="warning")
            return
        try:
            self.ctx.export_service.validate_backup(path_str)
        except DatabaseError as exc:
            if cleanup_after:
                Path(path_str).unlink(missing_ok=True)
            self.ctx.show_toast(str(exc), kind="error")
            return

        def _do_restore() -> None:
            try:
                safety_path = self.ctx.export_service.restore_backup(path_str)
                note = f" Safety backup saved at {safety_path}." if safety_path else ""
                self.ctx.show_toast(f"Database restored successfully.{note}", kind="success")
                self.ctx.refresh_app()
            except DatabaseError as exc:
                self.ctx.show_toast(str(exc), kind="error")
            finally:
                if cleanup_after:
                    Path(path_str).unlink(missing_ok=True)

        open_confirm_dialog(
            self.ctx,
            title="Restore Database Backup?",
            message=(
                f"This will replace current PennyTrack data with:\n{path_str}\n\n"
                "An automatic safety backup of your current database will be created first."
            ),
            confirm_label="Restore",
            on_confirm=_do_restore,
            destructive=True,
        )

    def build(self) -> ft.Column:
        pal = self.ctx.palette
        border = input_border(pal)
        settings = self.ctx.settings_service
        categories = self.ctx.expense_service.list_categories()
        sources = self.ctx.income_service.list_sources()

        header = page_header(
            palette=pal,
            title="Settings",
            subtitle="Customize appearance, preferences, categories, export, and backups.",
        )

        # --- Appearance & Preferences ---
        theme_switch = ft.Switch(
            label="Dark mode",
            value=(settings.get_theme_mode() == "dark"),
            on_change=lambda e: self.ctx.apply_theme("dark" if e.control.value else "light"),
        )
        currency_dd = ft.Dropdown(
            label="Currency Display Symbol",
            value=settings.get_currency_code(),
            options=[
                ft.DropdownOption(key=code, text=f"{code} ({sym})")
                for code, sym in SUPPORTED_CURRENCIES.items()
            ],
            border=border,
            on_select=lambda e: self._set_currency(e.control.value or "INR"),
        )
        saved_default_cat = settings.get_default_category_name()
        valid_cat_names = {c.name for c in categories}
        default_cat_value = (
            saved_default_cat
            if saved_default_cat in valid_cat_names
            else (categories[0].name if categories else None)
        )
        default_cat_dd = ft.Dropdown(
            label="Default Expense Category",
            value=default_cat_value,
            options=[ft.DropdownOption(key=c.name, text=c.name) for c in categories],
            border=border,
            on_select=lambda e: self._set_default_category(e.control.value or "Food"),
        )
        warn_field = ft.TextField(
            label="Budget Warning (%)",
            value=str(settings.get_budget_warning_percent()),
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.InputFilter(regex_string=r"^\d*$", allow=True),
            border=border,
        )
        limit_field = ft.TextField(
            label="Budget Limit Alert (%)",
            value=str(settings.get_budget_limit_percent()),
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.InputFilter(regex_string=r"^\d*$", allow=True),
            border=border,
        )

        def _save_thresholds(_e: ft.ControlEvent) -> None:
            try:
                warn_val = int(warn_field.value or "0")
                limit_val = int(limit_field.value or "0")
                settings.set_budget_thresholds(warn_val, limit_val)
                self.ctx.show_toast("Budget alert thresholds saved.", kind="success")
                self.ctx.refresh_app()
            except ValueError as exc:
                self.ctx.show_toast(str(exc), kind="error")

        prefs_card = surface_card(
            palette=pal,
            content=ft.Column(
                spacing=14,
                tight=True,
                controls=[
                    ft.Text("Preferences", size=16, weight=ft.FontWeight.BOLD, color=pal.text_primary),
                    theme_switch,
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        controls=[
                            ft.Column(col={"xs": 12, "sm": 6}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[currency_dd]),
                            ft.Column(col={"xs": 12, "sm": 6}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[default_cat_dd]),
                        ],
                    ),
                    ft.Text(
                        "Note: Changing the currency symbol changes display formatting only; no exchange-rate conversion is performed.",
                        size=12,
                        color=pal.text_muted,
                    ),
                    ft.Divider(height=1, color=pal.border_subtle),
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(col={"xs": 12, "sm": 4}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[warn_field]),
                            ft.Column(col={"xs": 12, "sm": 4}, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True, controls=[limit_field]),
                            ft.Column(
                                col={"xs": 12, "sm": 4},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[
                                    ft.FilledButton(
                                        content="Save Thresholds",
                                        height=44,
                                        on_click=_save_thresholds,
                                        style=primary_button_style(pal),
                                    )
                                ],
                            ),
                        ],
                    ),
                ],
            ),
        )

        # --- Categories & Sources manager ---
        cat_rows: list[ft.Control] = []
        for cat in categories:
            def _edit_cat(_e, c=cat):
                open_category_dialog(self.ctx, category=c)

            def _del_cat(_e, c=cat):
                open_confirm_dialog(
                    self.ctx,
                    title="Delete Category?",
                    message=f"Delete category '{c.name}'? Categories currently used by expenses cannot be deleted.",
                    confirm_label="Delete",
                    on_confirm=lambda cid=c.id: self._delete_category(cid),
                )

            cat_rows.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=8, vertical=6),
                    border_radius=ft.BorderRadius.all(10),
                    bgcolor=pal.bg_subtle,
                    content=ft.Row(
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(resolve_icon(cat.icon), color=cat.color, size=18),
                            ft.Text(
                                cat.name,
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=pal.text_primary,
                                expand=True,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.EDIT_OUTLINED,
                                icon_size=17,
                                tooltip="Edit category",
                                on_click=_edit_cat,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                                icon_size=17,
                                icon_color=pal.expense_color,
                                tooltip="Delete category",
                                on_click=_del_cat,
                            ),
                        ],
                    ),
                )
            )

        compact_pad = ft.Padding.symmetric(horizontal=12, vertical=10)
        new_source_field = ft.TextField(
            label="New source",
            hint_text="e.g. Rental Income",
            border=border,
            dense=True,
            text_size=14,
            content_padding=compact_pad,
        )

        def _add_source(_e: ft.ControlEvent) -> None:
            try:
                self.ctx.income_service.create_source(new_source_field.value or "")
                self.ctx.show_toast("Income source added.", kind="success")
                self.ctx.refresh_app()
            except ValueError as exc:
                self.ctx.show_toast(str(exc), kind="error")

        source_chips = [
            ft.Chip(
                label=ft.Text(s.name, size=12, weight=ft.FontWeight.W_500),
                bgcolor=pal.bg_subtle,
            )
            for s in sources
        ]

        categories_card = surface_card(
            palette=pal,
            content=ft.Column(
                spacing=16,
                tight=True,
                controls=[
                    ft.ResponsiveRow(
                        spacing=10,
                        run_spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(
                                "Expense Categories",
                                col={"xs": 12, "sm": 7},
                                size=16,
                                weight=ft.FontWeight.BOLD,
                                color=pal.text_primary,
                            ),
                            ft.Column(
                                col={"xs": 12, "sm": 5},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[
                                    ft.FilledButton(
                                        content="New Category",
                                        icon=ft.Icons.ADD_ROUNDED,
                                        height=42,
                                        on_click=lambda _e: open_category_dialog(self.ctx),
                                        style=primary_button_style(pal),
                                    )
                                ],
                            ),
                        ],
                    ),
                    ft.Column(spacing=8, tight=True, controls=cat_rows),
                    ft.Divider(height=1, color=pal.border_subtle),
                    ft.Text("Income Sources", size=15, weight=ft.FontWeight.BOLD, color=pal.text_primary),
                    ft.Row(spacing=8, run_spacing=8, wrap=True, controls=source_chips),
                    ft.ResponsiveRow(
                        spacing=10,
                        run_spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(
                                col={"xs": 12, "sm": 8},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[new_source_field],
                            ),
                            ft.Column(
                                col={"xs": 12, "sm": 4},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[
                                    ft.OutlinedButton(
                                        content="Add Source",
                                        icon=ft.Icons.ADD_ROUNDED,
                                        height=44,
                                        on_click=_add_source,
                                    )
                                ],
                            ),
                        ],
                    ),
                ],
            ),
        )

        # --- Data Export & Database Backup ---
        restore_path_field = ft.TextField(
            label="Backup file path",
            hint_text="Paste path to a .db backup",
            border=border,
            dense=True,
            text_size=14,
            content_padding=compact_pad,
        )

        data_card = surface_card(
            palette=pal,
            content=ft.Column(
                spacing=16,
                tight=True,
                controls=[
                    ft.Column(
                        spacing=4,
                        tight=True,
                        controls=[
                            ft.Text("Export & Backup", size=16, weight=ft.FontWeight.BOLD, color=pal.text_primary),
                            ft.Text(
                                "Export all transactions to CSV with exact rupee values, or create and restore validated SQLite backups.",
                                size=13,
                                color=pal.text_muted,
                            ),
                        ],
                    ),
                    ft.ResponsiveRow(
                        spacing=10,
                        run_spacing=10,
                        controls=[
                            ft.Column(
                                col={"xs": 12, "sm": 6},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[
                                    ft.FilledButton(
                                        content="Quick Export CSV",
                                        icon=ft.Icons.DOWNLOAD_ROUNDED,
                                        height=44,
                                        on_click=self._export_csv_quick,
                                        style=primary_button_style(pal),
                                    )
                                ],
                            ),
                            ft.Column(
                                col={"xs": 12, "sm": 6},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[
                                    ft.OutlinedButton(
                                        content="Export CSV As...",
                                        icon=ft.Icons.UPLOAD_FILE_ROUNDED,
                                        height=44,
                                        on_click=self._export_csv_save_as,
                                    )
                                ],
                            ),
                            ft.Column(
                                col={"xs": 12, "sm": 6},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[
                                    ft.OutlinedButton(
                                        content="Create DB Backup",
                                        icon=ft.Icons.BACKUP_OUTLINED,
                                        height=44,
                                        on_click=self._create_backup,
                                    )
                                ],
                            ),
                            ft.Column(
                                col={"xs": 12, "sm": 6},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[
                                    ft.OutlinedButton(
                                        content="Restore Backup...",
                                        icon=ft.Icons.RESTORE_ROUNDED,
                                        height=44,
                                        on_click=self._pick_and_restore_backup,
                                    )
                                ],
                            ),
                        ],
                    ),
                    ft.Divider(height=1, color=pal.border_subtle),
                    ft.ResponsiveRow(
                        spacing=10,
                        run_spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(
                                col={"xs": 12, "md": 8},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[restore_path_field],
                            ),
                            ft.Column(
                                col={"xs": 12, "md": 4},
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                tight=True,
                                controls=[
                                    ft.OutlinedButton(
                                        content="Verify & Restore",
                                        height=44,
                                        on_click=lambda _e: self._confirm_restore(
                                            (restore_path_field.value or "").strip()
                                        ),
                                    )
                                ],
                            ),
                        ],
                    ),
                    ft.Column(
                        spacing=4,
                        tight=True,
                        controls=[
                            ft.Text(
                                f"Exports: {self.ctx.export_service.default_export_dir()}",
                                size=11,
                                color=pal.text_muted,
                                selectable=True,
                            ),
                            ft.Text(
                                f"Backups: {self.ctx.export_service.default_backup_dir()}",
                                size=11,
                                color=pal.text_muted,
                                selectable=True,
                            ),
                        ],
                    ),
                ],
            ),
        )

        # --- Application Info ---
        info_rows = [
            ("Application", f"{APP_TITLE} v{APP_VERSION}"),
            ("Storage Mode", "100% Local / Offline SQLite"),
            ("Currency Precision", "Exact integer paise (Decimal parsing)"),
            ("Schema Version", f"v{CURRENT_SCHEMA_VERSION}"),
            ("Database File", str(self.ctx.db.db_path)),
        ]
        about_card = surface_card(
            palette=pal,
            content=ft.Column(
                spacing=10,
                tight=True,
                controls=[
                    ft.Text("About PennyTrack", size=16, weight=ft.FontWeight.BOLD, color=pal.text_primary),
                ]
                + [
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
                                selectable=True,
                                expand=True,
                                text_align=ft.TextAlign.END,
                            ),
                        ],
                    )
                    for k, v in info_rows
                ],
            ),
        )

        return ft.Column(
            spacing=18,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[header, prefs_card, categories_card, data_card, about_card],
        )

    def _set_currency(self, code: str) -> None:
        try:
            self.ctx.settings_service.set_currency_code(code)
            self.ctx.show_toast(f"Currency display set to {code}.", kind="success")
            self.ctx.refresh_app()
        except ValueError as exc:
            self.ctx.show_toast(str(exc), kind="error")

    def _set_default_category(self, name: str) -> None:
        try:
            self.ctx.settings_service.set_default_category_name(name)
            self.ctx.show_toast(f"Default category set to {name}.", kind="success")
        except ValueError as exc:
            self.ctx.show_toast(str(exc), kind="error")

    def _delete_category(self, category_id: int) -> None:
        try:
            self.ctx.expense_service.delete_category(category_id)
            self.ctx.show_toast("Category deleted.", kind="info")
        except ValueError as exc:
            self.ctx.show_toast(str(exc), kind="warning")
        except Exception:
            self.ctx.show_toast("Could not delete category.", kind="error")
        self.ctx.refresh_app()
