"""Unit tests for PennyTrack's exact money helpers (`money.py`).

Uses Python's built-in `unittest` module with no external dependencies.
"""

import unittest

from money import (
    MAX_AMOUNT_INPUT_LENGTH,
    SQLITE_MAX_INT64,
    format_paise,
    parse_rupees_to_paise,
)


class TestParseRupeesToPaise(unittest.TestCase):
    """Test exact string-to-integer-paise conversion rules."""

    # ------------------------------------------------------------------
    # Valid formats and classic floating-point precision traps
    # ------------------------------------------------------------------

    def test_accepts_required_valid_formats(self) -> None:
        """Whole rupees, 1/2 decimals, leading dot, and leading zeros work."""
        cases = [
            ("10", 1000),
            ("10.5", 1050),
            ("10.50", 1050),
            (".50", 50),
            (".05", 5),
            ("0012.50", 1250),
            ("  1250.5  ", 125050),
            ("99", 9900),
        ]
        for raw_value, expected in cases:
            with self.subTest(raw_value=raw_value):
                result = parse_rupees_to_paise(raw_value)
                self.assertEqual(result, expected)
                self.assertIs(type(result), int)

    def test_handles_classic_float_precision_traps_exactly(self) -> None:
        """Values that lose precision with float * 100 must stay exact."""
        cases = [
            ("19.99", 1999),  # int(19.99 * 100) would wrongly give 1998
            ("0.10", 10),
            ("0.20", 20),
            ("0.29", 29),
            ("1.10", 110),
            ("2.30", 230),
            ("100.05", 10005),
        ]
        for raw_value, expected in cases:
            with self.subTest(raw_value=raw_value):
                self.assertEqual(parse_rupees_to_paise(raw_value), expected)

        # Adding exact integers avoids 0.1 + 0.2 = 0.30000000000000004
        total = parse_rupees_to_paise("0.10") + parse_rupees_to_paise("0.20")
        self.assertEqual(total, 30)
        self.assertEqual(format_paise(total), "₹0.30")

    # ------------------------------------------------------------------
    # Sub-paisa / extra decimal places (no silent rounding allowed)
    # ------------------------------------------------------------------

    def test_rejects_more_than_two_decimal_places_including_trailing_zeros(self) -> None:
        """Inputs with >2 decimals, even trailing zeros like 10.500, must fail."""
        for raw_value in ("10.500", "10.555", "0.001", "0.000", ".123", "1.2345"):
            with self.subTest(raw_value=raw_value):
                with self.assertRaisesRegex(ValueError, "at most 2 decimal places"):
                    parse_rupees_to_paise(raw_value)

    # ------------------------------------------------------------------
    # Invalid syntax, scientific notation, underscores, and length limits
    # ------------------------------------------------------------------

    def test_rejects_scientific_notation(self) -> None:
        """Scientific notation must be rejected before Decimal processing."""
        for raw_value in ("1e5", "1E2", "1.5e2", "1e-2", "1e309", "-1e309", "1e999999"):
            with self.subTest(raw_value=raw_value):
                with self.assertRaisesRegex(ValueError, "Scientific notation"):
                    parse_rupees_to_paise(raw_value)

    def test_rejects_underscores(self) -> None:
        """Python underscore separators accepted by Decimal must be rejected."""
        for raw_value in ("1_000", "10_0.50", "10.5_0"):
            with self.subTest(raw_value=raw_value):
                with self.assertRaisesRegex(ValueError, "underscores"):
                    parse_rupees_to_paise(raw_value)

    def test_rejects_invalid_formats(self) -> None:
        """Letters, lone dot, trailing dot, commas, plus sign, currency symbols fail."""
        for raw_value in ("abc", ".", "10.", "12..5", "₹100", "1,000", "+10", "10 0"):
            with self.subTest(raw_value=raw_value):
                with self.assertRaisesRegex(ValueError, "Enter a valid number"):
                    parse_rupees_to_paise(raw_value)

    def test_rejects_empty_and_non_string_inputs(self) -> None:
        """Empty strings, whitespace, and non-string inputs must fail."""
        for raw_value in ("", "   ", None):
            with self.subTest(raw_value=raw_value):
                with self.assertRaisesRegex(ValueError, "Please enter an amount"):
                    parse_rupees_to_paise(raw_value)  # type: ignore[arg-type]

    def test_rejects_overly_long_inputs(self) -> None:
        """Inputs longer than MAX_AMOUNT_INPUT_LENGTH must be rejected immediately."""
        too_long = "1" * (MAX_AMOUNT_INPUT_LENGTH + 1)
        with self.assertRaisesRegex(ValueError, "too long"):
            parse_rupees_to_paise(too_long)

    # ------------------------------------------------------------------
    # Non-finite, zero, negative, and SQLite int64 range checks
    # ------------------------------------------------------------------

    def test_rejects_non_finite_tokens(self) -> None:
        """NaN, sNaN, and positive/negative Infinity must be rejected."""
        for raw_value in (
            "nan",
            "NaN",
            "NAN",
            "-nan",
            "+nan",
            "sNaN",
            "inf",
            "+inf",
            "-inf",
            "Infinity",
            "+Infinity",
            "-Infinity",
        ):
            with self.subTest(raw_value=raw_value):
                with self.assertRaisesRegex(ValueError, "finite number"):
                    parse_rupees_to_paise(raw_value)

    def test_rejects_zero_and_negative_amounts(self) -> None:
        """Zero and negative values must be rejected."""
        for raw_value in ("0", "0.0", "0.00", ".0", ".00", "-0", "-0.0", "-1", "-0.01", "-99.50"):
            with self.subTest(raw_value=raw_value):
                with self.assertRaisesRegex(ValueError, "greater than zero"):
                    parse_rupees_to_paise(raw_value)

    def test_enforces_sqlite_int64_range(self) -> None:
        """Exact int64 max passes; one paisa higher and 32-digit input fail."""
        self.assertEqual(
            parse_rupees_to_paise("92233720368547758.07"),
            SQLITE_MAX_INT64,
        )
        with self.assertRaisesRegex(ValueError, "too large"):
            parse_rupees_to_paise("92233720368547758.08")
        # 32-character input exceeds default 28-digit Decimal precision if
        # multiplied before the upper-bound check; verify it rejects cleanly.
        with self.assertRaisesRegex(ValueError, "too large"):
            parse_rupees_to_paise("9" * 29 + ".99")


class TestFormatPaise(unittest.TestCase):
    """Test integer-only paise-to-rupee formatting."""

    def test_formats_common_and_edge_values(self) -> None:
        """Verify Western comma grouping, zero padding, and negative sign placement."""
        cases = [
            (0, "₹0.00"),
            (5, "₹0.05"),
            (50, "₹0.50"),
            (99, "₹0.99"),
            (100, "₹1.00"),
            (125050, "₹1,250.50"),
            (100000000, "₹1,000,000.00"),
            (-25000, "-₹250.00"),
            (-5, "-₹0.05"),
        ]
        for amount_paise, expected in cases:
            with self.subTest(amount_paise=amount_paise):
                self.assertEqual(format_paise(amount_paise), expected)

    def test_rejects_non_integer_and_bool_values(self) -> None:
        """Floats, strings, and booleans must raise TypeError."""
        for bad_value in (10.5, "1050", True, False, None):
            with self.subTest(bad_value=bad_value):
                with self.assertRaises(TypeError):
                    format_paise(bad_value)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
