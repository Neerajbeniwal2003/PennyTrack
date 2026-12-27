"""Unit tests for PennyTrack's expense validation logic (`validation.py`).

Uses Python's built-in `unittest` module so no extra dependencies are needed.
These tests run completely independently of Flet and the dashboard UI.
"""

import unittest

from validation import ExpenseValidationResult, validate_expense


class TestValidateExpense(unittest.TestCase):
    """Verify valid, empty, invalid, zero, negative, and non-finite amounts."""

    # ------------------------------------------------------------------
    # Non-finite values: NaN, sNaN, positive infinity, negative infinity
    # ------------------------------------------------------------------

    def test_rejects_nan_variants(self) -> None:
        """NaN strings must be rejected with a finite-number error message."""
        for raw_value in ("nan", "NaN", "NAN", "-nan", "+nan", "sNaN", "  nan  "):
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Food", "Test")
                self.assertIsInstance(result, ExpenseValidationResult)
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.amount_paise)
                self.assertEqual(
                    result.amount_error,
                    "Enter a valid finite number (for example, 250 or 99.50).",
                )
                self.assertIsNone(result.category_error)
                self.assertEqual(result.message, result.amount_error)

    def test_rejects_infinity_variants(self) -> None:
        """Positive and negative infinity tokens must be rejected."""
        for raw_value in ("inf", "+inf", "-inf", "Infinity", "+Infinity", "-Infinity"):
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Bills", "Huge value")
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.amount_paise)
                self.assertEqual(
                    result.amount_error,
                    "Enter a valid finite number (for example, 250 or 99.50).",
                )
                self.assertIsNone(result.category_error)
                self.assertEqual(result.message, result.amount_error)

    # ------------------------------------------------------------------
    # Sub-paisa, scientific notation, underscores, and invalid syntax
    # ------------------------------------------------------------------

    def test_rejects_more_than_two_decimal_places(self) -> None:
        """More than 2 decimals (including trailing zeros like 10.500) must fail."""
        for raw_value in ("10.500", "10.555", "0.001"):
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Food", "")
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.amount_paise)
                self.assertIn("at most 2 decimal places", result.amount_error or "")

    def test_rejects_scientific_notation_and_underscores(self) -> None:
        """Scientific notation and underscores must be rejected."""
        for raw_value in ("1e5", "1e309", "-1e309", "1_000"):
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Bills", "")
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.amount_paise)
                self.assertIsNotNone(result.amount_error)

    def test_rejects_empty_and_whitespace_amounts(self) -> None:
        """None, empty string, and whitespace-only amounts must fail."""
        for raw_value in (None, "", "   "):
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Food", "")
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.amount_paise)
                self.assertEqual(result.amount_error, "Please enter an amount.")
                self.assertIsNone(result.category_error)

    def test_rejects_invalid_non_numeric_amounts(self) -> None:
        """Non-numeric strings and malformed decimals must fail."""
        for raw_value in ("abc", ".", "10.", "12..5", "₹100", "1,000"):
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Shopping", "")
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.amount_paise)
                self.assertEqual(
                    result.amount_error,
                    "Enter a valid number (for example, 250 or 99.50).",
                )
                self.assertIsNone(result.category_error)

    def test_rejects_zero_amounts(self) -> None:
        """Zero in any decimal form must be rejected as not greater than zero."""
        for raw_value in ("0", "0.0", "0.00", ".00", "-0.0"):
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Food", "")
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.amount_paise)
                self.assertEqual(
                    result.amount_error,
                    "Amount must be greater than zero.",
                )

    def test_rejects_negative_amounts(self) -> None:
        """Finite negative amounts must be rejected."""
        for raw_value in ("-1", "-0.01", "-99.50"):
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Other", "")
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.amount_paise)
                self.assertEqual(
                    result.amount_error,
                    "Amount must be greater than zero.",
                )

    # ------------------------------------------------------------------
    # Category and combined error checks
    # ------------------------------------------------------------------

    def test_rejects_missing_category(self) -> None:
        """A valid amount without a selected category must fail."""
        result = validate_expense("250", None, "Lunch")
        self.assertFalse(result.is_valid)
        self.assertIsNone(result.amount_paise)
        self.assertIsNone(result.amount_error)
        self.assertEqual(result.category_error, "Please select a category.")

    def test_non_finite_amount_and_missing_category_show_combined_summary(self) -> None:
        """When both fail, both field errors and the combined summary are set."""
        result = validate_expense("nan", None, "")
        self.assertFalse(result.is_valid)
        self.assertIsNone(result.amount_paise)
        self.assertIsNotNone(result.amount_error)
        self.assertIsNotNone(result.category_error)
        self.assertEqual(
            result.message,
            "Please enter a valid positive amount and select a category.",
        )

    # ------------------------------------------------------------------
    # Valid submissions (stored as integer paise, displayed as rupees)
    # ------------------------------------------------------------------

    def test_accepts_valid_amount_with_description(self) -> None:
        """Valid input returns integer paise and a formatted rupee message."""
        result = validate_expense(" 1250.5 ", "Bills", "  Electricity bill  ")
        self.assertTrue(result.is_valid)
        self.assertEqual(result.amount_paise, 125050)
        self.assertIs(type(result.amount_paise), int)
        self.assertEqual(result.category, "Bills")
        self.assertEqual(result.description, "Electricity bill")
        self.assertIsNone(result.amount_error)
        self.assertIsNone(result.category_error)
        self.assertIn("₹1,250.50", result.message)
        self.assertIn("Bills", result.message)
        self.assertIn("Electricity bill", result.message)

    def test_accepts_valid_formats_and_precision_trap(self) -> None:
        """Verify 10, 10.5, 10.50, .50, 0012.50, and 19.99 convert exactly."""
        cases = [
            ("10", 1000, "₹10.00"),
            ("10.5", 1050, "₹10.50"),
            ("10.50", 1050, "₹10.50"),
            (".50", 50, "₹0.50"),
            ("0012.50", 1250, "₹12.50"),
            ("19.99", 1999, "₹19.99"),
            ("99", 9900, "₹99.00"),
        ]
        for raw_value, expected_paise, expected_text in cases:
            with self.subTest(raw_value=raw_value):
                result = validate_expense(raw_value, "Other", "")
                self.assertTrue(result.is_valid)
                self.assertEqual(result.amount_paise, expected_paise)
                self.assertIs(type(result.amount_paise), int)
                self.assertIn(expected_text, result.message)


if __name__ == "__main__":
    unittest.main()
