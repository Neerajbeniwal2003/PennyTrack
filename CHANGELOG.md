# Changelog

All notable changes to PennyTrack will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-28

### Added
- Responsive multi-page Flet 1.2.1 application (`Dashboard`, `Transactions`, `Budgets`, `Analytics`, `Settings`) with desktop `NavigationRail` and mobile `NavigationBar`.
- Exact integer-paise currency engine (`money.py`) powered by Python's `Decimal` module (`parse_rupees_to_paise()` and `format_paise()`), rejecting non-finite values, scientific notation, underscores, >2 decimal places, zero, negatives, and out-of-range values.
- Offline SQLite persistence (`database.py`) with schema migration support (`v1`), foreign-key enforcement, positive-amount `CHECK` constraints, partial unique budget indexes, and platform-appropriate storage (`FLET_APP_STORAGE_DATA` on Android, `%LOCALAPPDATA%\PennyTrack` on Windows).
- Expense management (add, edit, delete with confirmation, details, date picker, optional payment method) and custom category management with delete protection.
- Separate income management (add, edit, delete with confirmation, custom income sources).
- Unified Transaction History with search, type/category/month/custom date-range filters, sorting, and pagination.
- Monthly total and category budgets with configurable warning/limit thresholds (defaults: `80%` / `100%`).
- Analytics & Reports with period presets, custom date range, pure-Flet responsive charts, ranked top categories, and exact average daily spending.
- Exact UTF-8 CSV export (`Quick Export` and `Save As`), plus online SQLite backup and validated restore (with automatic pre-restore safety backup).
- Light and Dark themes, currency display symbol preference, and persistent file logging.
- Android packaging configuration (`pyproject.toml`) for `com.neeraj.pennytrack` with `android.permission.INTERNET` disabled.
- Automated `unittest` suite (47 tests) covering money conversion, validation, database integrity, expenses, income, budgets, analytics, and export/backup.
- First `arm64-v8a` APK built and tested on a Realme Narzo 70 Turbo.
