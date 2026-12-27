"""CSV export and safe SQLite backup/restore service."""

import csv
from datetime import datetime
from pathlib import Path
from typing import Optional

from database import DatabaseError, DatabaseManager
from money import PAISE_PER_RUPEE
from services.analytics_service import AnalyticsService


def _paise_to_plain_decimal_str(amount_paise: int) -> str:
    """Format integer paise as plain `1250.50` without currency symbols or commas.

    Plain numeric text opens cleanly in Excel, Google Sheets, and scripts
    while keeping 100% exact decimal digits via integer `divmod`.
    """
    sign = "-" if amount_paise < 0 else ""
    rupees, paise = divmod(abs(amount_paise), PAISE_PER_RUPEE)
    return f"{sign}{rupees}.{paise:02d}"


class ExportService:
    """Exports exact transaction CSVs and manages validated database backups."""

    def __init__(
        self,
        db: DatabaseManager,
        analytics_service: AnalyticsService,
    ) -> None:
        self.db = db
        self.analytics_service = analytics_service

    def default_export_dir(self) -> Path:
        export_dir = self.db.db_path.parent / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        return export_dir

    def default_backup_dir(self) -> Path:
        backup_dir = self.db.db_path.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        return backup_dir

    def build_csv_text(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> tuple[str, int]:
        """Generate UTF-8 CSV content for transactions and return `(csv_text, count)`."""
        import io

        records, total = self.analytics_service.list_transactions(
            start_date=start_date,
            end_date=end_date,
            sort="date_asc",
        )
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "ID",
                "Type",
                "Amount",
                "Category/Source",
                "Description",
                "Date",
                "Payment Method",
            ]
        )
        for rec in records:
            writer.writerow(
                [
                    rec.record_id,
                    rec.transaction_type.capitalize(),
                    _paise_to_plain_decimal_str(rec.amount_paise),
                    rec.label,
                    rec.description,
                    rec.transaction_date,
                    rec.payment_method,
                ]
            )
        return buffer.getvalue(), total

    def export_transactions_csv(
        self,
        destination: Optional[Path | str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> tuple[Path, int]:
        """Write transactions to a UTF-8 CSV file and return `(path, row_count)`."""
        if destination is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest_path = self.default_export_dir() / f"pennytrack_transactions_{stamp}.csv"
        else:
            dest_path = Path(destination)
            dest_path.parent.mkdir(parents=True, exist_ok=True)

        csv_text, count = self.build_csv_text(start_date=start_date, end_date=end_date)
        try:
            # Use newline="" because Python's csv.writer already emits \r\n;
            # without it Windows would double-translate line endings into blank rows.
            with dest_path.open("w", encoding="utf-8-sig", newline="") as fh:
                fh.write(csv_text)
        except OSError as exc:
            raise DatabaseError(f"Could not write CSV file: {exc}") from exc
        return dest_path, count

    def create_backup(self, destination: Optional[Path | str] = None) -> Path:
        """Create a consistent SQLite backup file."""
        if destination is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest_path = self.default_backup_dir() / f"pennytrack_backup_{stamp}.db"
        else:
            dest_path = Path(destination)
        return self.db.backup_to(dest_path)

    def validate_backup(self, backup_path: Path | str) -> None:
        self.db.validate_backup_file(backup_path)

    def restore_backup(self, backup_path: Path | str) -> Optional[Path]:
        return self.db.restore_from(backup_path)
