"""Shared constants, defaults, and design tokens for PennyTrack.

Keeping text values, default categories, payment methods, thresholds, and
colors in one place ensures a consistent experience across every module.
"""

# ---------------------------------------------------------------------------
# Application metadata and domain defaults
# ---------------------------------------------------------------------------

APP_TITLE = "PennyTrack"
APP_VERSION = "1.0.0"
APP_SUBTITLE = "Personal expense & budget tracker — offline, exact, and built for clarity."
CURRENCY_SYMBOL = "₹"
DEFAULT_CURRENCY_CODE = "INR"

# Supported currency display options (conversion between currencies is NOT
# performed automatically; this only controls the display symbol/code).
SUPPORTED_CURRENCIES = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}

# Validation and pagination limits
MAX_DESCRIPTION_LENGTH = 200
MAX_CATEGORY_NAME_LENGTH = 40
TRANSACTIONS_PAGE_SIZE = 20

# Default budget warning thresholds (percent used)
DEFAULT_BUDGET_WARNING_PERCENT = 80
DEFAULT_BUDGET_LIMIT_PERCENT = 100

# Default payment method options (blank allowed since it is optional)
PAYMENT_METHODS = [
    "UPI",
    "Cash",
    "Debit Card",
    "Credit Card",
    "Net Banking",
    "Wallet",
    "Other",
]

# Default expense categories seeded into SQLite on first run.
# Each entry is (name, icon_key, hex_color).
DEFAULT_EXPENSE_CATEGORIES = [
    ("Food", "restaurant", "#EA580C"),
    ("Transport", "directions_car", "#2563EB"),
    ("Shopping", "shopping_bag", "#7C3AED"),
    ("Bills", "bolt", "#D97706"),
    ("Entertainment", "movie", "#DB2777"),
    ("Health", "local_hospital", "#DC2626"),
    ("Education", "school", "#0891B2"),
    ("Groceries", "local_grocery_store", "#16A34A"),
    ("Travel", "flight", "#4F46E5"),
    ("Other", "more_horiz", "#64748B"),
]

# Kept for backward compatibility with existing references.
EXPENSE_CATEGORIES = [item[0] for item in DEFAULT_EXPENSE_CATEGORIES]

# Default income sources seeded into SQLite on first run.
DEFAULT_INCOME_SOURCES = [
    "Salary",
    "Freelancing",
    "Business",
    "Investment",
    "Gift",
    "Other",
]

# Palette choices exposed when users create/edit custom expense categories.
CATEGORY_COLOR_OPTIONS = [
    "#2563EB",
    "#16A34A",
    "#EA580C",
    "#7C3AED",
    "#DC2626",
    "#0891B2",
    "#D97706",
    "#DB2777",
    "#4F46E5",
    "#64748B",
]

# ---------------------------------------------------------------------------
# Color tokens (light theme defaults — full light/dark palettes live in ui/theme.py)
# ---------------------------------------------------------------------------

BG_PAGE = "#F4F6F9"
BG_CARD = "#FFFFFF"
BORDER_SUBTLE = "#E2E8F0"
BORDER_INPUT = "#CBD5E1"

TEXT_PRIMARY = "#0F172A"
TEXT_SECONDARY = "#475569"
TEXT_MUTED = "#64748B"

ACCENT_BLUE = "#2563EB"
ACCENT_BLUE_DARK = "#1D4ED8"
ACCENT_BLUE_SOFT = "#EFF6FF"

EXPENSE_ICON_BG = "#F1F5F9"
EXPENSE_ICON_COLOR = "#334155"

SUCCESS_BG = "#F0FDF4"
SUCCESS_BORDER = "#BBF7D0"
SUCCESS_TEXT = "#15803D"

WARNING_BG = "#FFFBEB"
WARNING_BORDER = "#FDE68A"
WARNING_TEXT = "#B45309"

ERROR_BG = "#FEF2F2"
ERROR_BORDER = "#FECACA"
ERROR_TEXT = "#B91C1C"

# ---------------------------------------------------------------------------
# Layout spacing and corner radius tokens
# ---------------------------------------------------------------------------

MAX_CONTENT_WIDTH = 1120
CARD_RADIUS = 16
INPUT_RADIUS = 12
BANNER_RADIUS = 10
MOBILE_BREAKPOINT = 780
