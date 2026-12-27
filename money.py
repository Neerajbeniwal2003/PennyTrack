"""Exact monetary conversion and formatting helpers for PennyTrack.

Why integer paise instead of float?
    Computers store `float` values in binary (base 2), so decimal prices like
    19.99 cannot be represented exactly. Multiplying floats can lose a paisa
    (for example: int(19.99 * 100) becomes 1998 in Python).

    To stay 100% exact, this module:
    1. Checks the raw user text before parsing.
    2. Parses valid text with Python's standard-library `Decimal` (base 10).
    3. Converts the amount to a plain Python `int` representing paise.
    4. Formats integer paise back to rupees using integer division (`divmod`).

This module has NO Flet or database imports, so validation, UI, and future
SQLite code can all share it safely.
"""

from decimal import Decimal, InvalidOperation
import re

from constants import CURRENCY_SYMBOL

# ---------------------------------------------------------------------------
# Monetary constants and safety limits
# ---------------------------------------------------------------------------

PAISE_PER_RUPEE = 100

# SQLite stores INTEGER values as signed 64-bit integers.
SQLITE_MAX_INT64 = (1 << 63) - 1  # 9,223,372,036,854,775,807 paise

# Highest rupee value whose paise representation still fits in signed int64.
MAX_AMOUNT_RUPEES = Decimal("92233720368547758.07")

# Reject overly long strings before Decimal parsing to prevent slow work.
# The largest valid int64 amount with 2 decimal places is 20 characters, so
# 32 characters still allows reasonable leading zeros like "0012.50".
MAX_AMOUNT_INPUT_LENGTH = 32

# ---------------------------------------------------------------------------
# Input syntax patterns (checked BEFORE calling Decimal)
# ---------------------------------------------------------------------------

_NON_FINITE_TOKENS = {"nan", "snan", "inf", "infinity"}
_SCIENTIFIC_NOTATION_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)[eE][+-]?\d+$")
_NEGATIVE_NUMBER_RE = re.compile(r"^-(\d+(\.\d*)?|\.\d+)$")
_TOO_MANY_DECIMALS_RE = re.compile(r"^\d*\.\d{3,}$")
_VALID_PLAIN_AMOUNT_RE = re.compile(r"^(\d+(\.\d{1,2})?|\.\d{1,2})$")


def parse_rupees_to_paise(raw: str) -> int:
    """Convert a user-entered rupee string into exact integer paise.

    Accepted examples: "10", "10.5", "10.50", ".50", "0012.50".
    Rejected examples: empty text, "10.500", "10.555", "1e5", "1_000",
    "nan", "sNaN", "inf", "-inf", "0", "0.00", "-10", and values larger
    than SQLite's signed 64-bit integer limit.

    Args:
        raw: Raw amount text typed by the user.

    Returns:
        Positive Python `int` representing the amount in paise.

    Raises:
        ValueError: With a beginner-friendly message if the input is invalid.
    """
    # --- Step 1: Ensure we received a non-empty string ---
    if not isinstance(raw, str):
        raise ValueError("Please enter an amount.")

    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("Please enter an amount.")

    # --- Step 2: Guard against overly long inputs before regex/Decimal work ---
    if len(cleaned) > MAX_AMOUNT_INPUT_LENGTH:
        raise ValueError("Amount is too long. Please enter a shorter number.")

    # --- Step 3: Validate syntax before passing text to Decimal ---
    # Check named non-finite tokens first so users get a clear message.
    if cleaned.lstrip("+-").lower() in _NON_FINITE_TOKENS:
        raise ValueError("Enter a valid finite number (for example, 250 or 99.50).")

    # Python's Decimal accepts underscores ("1_000") and scientific notation
    # ("1e5"), so explicitly block both before parsing.
    if "_" in cleaned:
        raise ValueError(
            "Enter a valid number without underscores (for example, 1000 or 99.50)."
        )

    if _SCIENTIFIC_NOTATION_RE.fullmatch(cleaned):
        raise ValueError(
            "Scientific notation is not allowed. Enter a plain number "
            "(for example, 250 or 99.50)."
        )

    if _NEGATIVE_NUMBER_RE.fullmatch(cleaned):
        raise ValueError("Amount must be greater than zero.")

    # Reject any input with more than 2 decimal digits, including trailing
    # zeros like "10.500", so nothing is ever silently rounded or truncated.
    if _TOO_MANY_DECIMALS_RE.fullmatch(cleaned):
        raise ValueError("Enter at most 2 decimal places (for example, 10.50).")

    if not _VALID_PLAIN_AMOUNT_RE.fullmatch(cleaned):
        raise ValueError("Enter a valid number (for example, 250 or 99.50).")

    # --- Step 4: Parse exactly using Decimal (never float) ---
    try:
        parsed_rupees = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(
            "Enter a valid number (for example, 250 or 99.50)."
        ) from exc

    # Always check finiteness before numeric comparisons (safe for NaN/sNaN/Inf).
    if not parsed_rupees.is_finite():
        raise ValueError("Enter a valid finite number (for example, 250 or 99.50).")

    if parsed_rupees <= 0:
        raise ValueError("Amount must be greater than zero.")

    # Check the SQLite int64 upper bound BEFORE multiplying by 100 so even
    # a 32-digit input cannot lose precision during multiplication under
    # Python's default 28-digit Decimal context.
    if parsed_rupees > MAX_AMOUNT_RUPEES:
        raise ValueError("Amount is too large to store.")

    # --- Step 5: Exact conversion from rupees (Decimal) to paise (int) ---
    paise_decimal = parsed_rupees * PAISE_PER_RUPEE
    if paise_decimal != paise_decimal.to_integral_value():
        raise ValueError("Enter at most 2 decimal places (for example, 10.50).")

    amount_paise = int(paise_decimal)
    if amount_paise <= 0:
        raise ValueError("Amount must be greater than zero.")
    if amount_paise > SQLITE_MAX_INT64:
        raise ValueError("Amount is too large to store.")

    return amount_paise


def format_paise(
    amount_paise: int,
    currency_symbol: str = CURRENCY_SYMBOL,
) -> str:
    """Format integer paise into a rupee string using integer math only.

    Uses Western comma grouping (for example: 125050 -> "₹1,250.50").

    Examples:
        0       -> "₹0.00"
        5       -> "₹0.05"
        125050  -> "₹1,250.50"
        -25000  -> "-₹250.00"

    Args:
        amount_paise: Whole number of paise (must be an `int`, not `bool`).
        currency_symbol: Symbol displayed before the number (defaults to "₹").

    Returns:
        Formatted currency string such as "₹1,250.50".
    """
    # Reject booleans explicitly because in Python `isinstance(True, int)` is True.
    if not isinstance(amount_paise, int) or isinstance(amount_paise, bool):
        raise TypeError("amount_paise must be an integer.")

    sign = "-" if amount_paise < 0 else ""
    rupees, paise = divmod(abs(amount_paise), PAISE_PER_RUPEE)
    return f"{sign}{currency_symbol}{rupees:,}.{paise:02d}"
