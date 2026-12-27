"""Persisted user settings management."""

from constants import (
    CURRENCY_SYMBOL,
    DEFAULT_BUDGET_LIMIT_PERCENT,
    DEFAULT_BUDGET_WARNING_PERCENT,
    DEFAULT_CURRENCY_CODE,
    SUPPORTED_CURRENCIES,
)
from repositories.settings_repository import SettingsRepository


class SettingsService:
    """Typed wrapper around `SettingsRepository` with safe defaults."""

    def __init__(self, repo: SettingsRepository) -> None:
        self.repo = repo

    def get_currency_code(self) -> str:
        code = self.repo.get("currency_code", DEFAULT_CURRENCY_CODE) or DEFAULT_CURRENCY_CODE
        return code if code in SUPPORTED_CURRENCIES else DEFAULT_CURRENCY_CODE

    def get_currency_symbol(self) -> str:
        return SUPPORTED_CURRENCIES.get(self.get_currency_code(), CURRENCY_SYMBOL)

    def set_currency_code(self, code: str) -> None:
        if code not in SUPPORTED_CURRENCIES:
            raise ValueError("Unsupported currency code.")
        self.repo.set("currency_code", code)

    def get_theme_mode(self) -> str:
        mode = self.repo.get("theme_mode", "light") or "light"
        return mode if mode in ("light", "dark") else "light"

    def set_theme_mode(self, mode: str) -> None:
        if mode not in ("light", "dark"):
            raise ValueError("Theme mode must be 'light' or 'dark'.")
        self.repo.set("theme_mode", mode)

    def get_default_category_name(self) -> str:
        return self.repo.get("default_category_name", "Food") or "Food"

    def set_default_category_name(self, name: str) -> None:
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValueError("Default category name cannot be empty.")
        self.repo.set("default_category_name", cleaned)

    def get_budget_warning_percent(self) -> int:
        raw = self.repo.get("budget_warning_percent", str(DEFAULT_BUDGET_WARNING_PERCENT))
        try:
            value = int(raw or DEFAULT_BUDGET_WARNING_PERCENT)
            return value if 1 <= value <= 99 else DEFAULT_BUDGET_WARNING_PERCENT
        except ValueError:
            return DEFAULT_BUDGET_WARNING_PERCENT

    def set_budget_warning_percent(self, percent: int) -> None:
        if not (1 <= percent <= 99):
            raise ValueError("Warning threshold must be between 1% and 99%.")
        limit = self.get_budget_limit_percent()
        if percent >= limit:
            raise ValueError("Warning threshold must be less than the limit threshold.")
        self.repo.set("budget_warning_percent", str(percent))

    def get_budget_limit_percent(self) -> int:
        raw = self.repo.get("budget_limit_percent", str(DEFAULT_BUDGET_LIMIT_PERCENT))
        try:
            value = int(raw or DEFAULT_BUDGET_LIMIT_PERCENT)
            return value if 50 <= value <= 200 else DEFAULT_BUDGET_LIMIT_PERCENT
        except ValueError:
            return DEFAULT_BUDGET_LIMIT_PERCENT

    def set_budget_limit_percent(self, percent: int) -> None:
        if not (50 <= percent <= 200):
            raise ValueError("Limit threshold must be between 50% and 200%.")
        warning = self.get_budget_warning_percent()
        if percent <= warning:
            raise ValueError("Limit threshold must be greater than the warning threshold.")
        self.repo.set("budget_limit_percent", str(percent))

    def set_budget_thresholds(self, warning_percent: int, limit_percent: int) -> None:
        """Validate and save both budget alert thresholds atomically as a pair."""
        if not (1 <= warning_percent <= 99):
            raise ValueError("Warning threshold must be between 1% and 99%.")
        if not (50 <= limit_percent <= 200):
            raise ValueError("Limit threshold must be between 50% and 200%.")
        if warning_percent >= limit_percent:
            raise ValueError("Warning threshold must be lower than the limit threshold.")
        self.repo.set("budget_warning_percent", str(warning_percent))
        self.repo.set("budget_limit_percent", str(limit_percent))
