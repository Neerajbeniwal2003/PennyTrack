# PennyTrack

A clean, local-first, offline personal expense and budget tracker built with **Python 3.12**, **Flet 1.2.1**, and **SQLite**.

All monetary values are parsed using Python's `Decimal` module and stored in SQLite as **exact integer paise** — never floating-point numbers.

---

## Features

- **Dashboard**: Live balance (`total income - total expenses`), total income, total expenses, remaining monthly budget, today/week/month spending tiles, quick actions, income vs expenses bar chart, 6-month trend chart, category breakdown chart, recent transactions, and month navigation.
- **Expense Management**: Add, edit, delete (with confirmation), and inspect expense details. Supports categories, descriptions, date picker (`YYYY-MM-DD`), and optional payment methods (`UPI`, `Cash`, `Debit Card`, `Credit Card`, `Net Banking`, `Wallet`, `Other`).
- **Income Management**: Separate income records and income sources (`Salary`, `Freelancing`, `Business`, `Investment`, `Gift`, `Other`), add/edit/delete with confirmation, kept strictly separate from expenses.
- **Custom Categories**: Create, edit, and delete custom expense categories with icon and color choices. Categories referenced by existing expenses are protected against accidental deletion.
- **Transaction History**: Unified searchable history across expenses and income with type, category, month, and custom date-range filters, sorting (`Newest`, `Oldest`, `Amount high to low`, `Amount low to high`), and pagination (`20` items per page).
- **Monthly Budgets**: Set overall monthly and category-specific spending limits. Shows exact spent amount, remaining amount, integer percentage used, and configurable warning/limit thresholds (defaults: `80%` / `100%`).
- **Analytics & Reports**: Period presets (`This month`, `Previous month`, `Last 3 months`, `Last 6 months`, `Custom date range`), period income/expenses/net/average daily spend KPIs, income vs expenses comparison, monthly comparison chart, category distribution, and ranked top spending categories.
- **Data Export & Backup**: Export exact transactions to UTF-8 CSV (quick export or Save As dialog) and create/validate/restore local SQLite backups (integrity check, required-table check, confirmation prompt, and automatic pre-restore safety backup).
- **Settings**: Light/Dark theme switch, currency display symbol selector (default INR `₹`), default expense category, budget warning/limit thresholds, category/source management, export/backup tools, and database/app information.

---

## Screenshots

> Screenshots can be added under `docs/screenshots/` once captured.

| Desktop Dashboard | Mobile Dashboard |
| :---: | :---: |
| *Placeholder: `docs/screenshots/desktop-dashboard.png`* | *Placeholder: `docs/screenshots/mobile-dashboard.png`* |

| Transactions | Budgets | Analytics |
| :---: | :---: | :---: |
| *Placeholder: `docs/screenshots/transactions.png`* | *Placeholder: `docs/screenshots/budgets.png`* | *Placeholder: `docs/screenshots/analytics.png`* |

---

## Technology Stack

| Layer | Technology |
| --- | --- |
| Language | Python `3.12` |
| UI Framework | Flet `1.2.1` (cross-platform: Android, Desktop, Web) |
| Database | SQLite (`sqlite3`, Python standard library) |
| Exact Money Math | `decimal.Decimal` → integer paise (`money.py`) |
| Testing | `unittest` (Python standard library) |
| Runtime Dependencies | **Only `flet==1.2.1`** |

---

## Project Structure

```text
PennyTrack/
├── main.py                      # App entry point, DB startup, responsive nav shell
├── constants.py                 # App metadata, defaults, categories, thresholds, tokens
├── money.py                     # Exact Decimal <-> integer paise parsing & formatting
├── validation.py                # Input validation (pure Python, no Flet dependency)
├── database.py                  # SQLite connection, migrations, platform-safe paths, backup/restore
├── logging_config.py            # Console and persistent file logging
├── pyproject.toml               # Project metadata & Flet 1.2.1 Android build configuration
├── models/                      # Frozen dataclasses (Expense, Income, Budget, Category, TransactionRecord)
├── repositories/                # Parameterized SQLite CRUD & aggregate queries
├── services/                    # Business logic (expenses, income, budgets, analytics, export, settings)
├── ui/
│   ├── theme.py                 # Light & Dark Palette design system
│   ├── context.py               # Shared AppContext (services, theme, currency, toast helpers)
│   ├── components/              # Reusable cards, pure-Flet charts, dialogs, feedback banners
│   ├── dashboard.py             # Dashboard page
│   ├── transactions.py          # Transaction History page
│   ├── budgets.py               # Budgets page
│   ├── analytics.py             # Analytics & Reports page
│   └── settings.py              # Settings page
├── tests/                       # Automated unittest suite (47 tests)
├── docs/releases/v1.0.0.md      # Release notes draft for v1.0.0
├── CHANGELOG.md                 # Version history
└── AGENTS.md                    # Project development guidelines
```

---

## Installation & Development Setup (Windows)

1. **Clone the repository**
   ```powershell
   git clone https://github.com/Neerajbeniwal2003/PennyTrack.git
   cd PennyTrack
   ```
2. **Create and activate a Python 3.12 virtual environment**
   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
3. **Install dependencies**
   ```powershell
   pip install flet==1.2.1
   ```

---

## Running the Application

```powershell
.venv\Scripts\python.exe main.py
```

---

## Running Tests

All automated tests use temporary SQLite databases so real user data is never touched:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Android APK Build Instructions

PennyTrack is configured for Android packaging via `pyproject.toml` (`flet==1.2.1`, package ID `com.neeraj.pennytrack`, `android.permission.INTERNET` explicitly disabled for offline-first operation).

### Prerequisites
- Flutter SDK `3.50.4` on `PATH` (or managed by Flet)
- JDK `21` (`JAVA_HOME`)
- Android SDK (`ANDROID_HOME` and `ANDROID_SDK_ROOT`) with Android licenses accepted

*(Tip: On machines with limited `C:` space, you can place Flutter, Android SDK, JDK, `GRADLE_USER_HOME`, and `PUB_CACHE` on another drive such as `D:`.)*

### Build Command (`arm64-v8a`, recommended for modern Android phones)

```powershell
.venv\Scripts\flet.exe build apk --arch arm64-v8a --no-rich-output
```

Expected APK output:

```text
build\apk\pennytrack.apk
```

*(Omit `--arch arm64-v8a` if you want a larger universal APK supporting older 32-bit `armeabi-v7a` devices as well.)*

---

## Local Storage & Offline Behavior

PennyTrack works **100% offline** with no accounts, servers, analytics, or ads. The `android.permission.INTERNET` permission is explicitly stripped from the Android manifest in `pyproject.toml`.

All user data (`pennytrack.db`, `logs/`, `exports/`, and `backups/`) is stored in a persistent, platform-appropriate directory:

- **Android / Flet packages**: `FLET_APP_STORAGE_DATA`
- **Windows**: `%LOCALAPPDATA%\PennyTrack`
- **macOS**: `~/Library/Application Support/PennyTrack`
- **Linux**: `$XDG_DATA_HOME/pennytrack` (or `~/.local/share/pennytrack`)

---

## Current Limitations

- **Currency symbol vs. conversion**: Changing the currency option in Settings changes only the displayed symbol (`₹`, `$`, `€`, `£`); no automatic exchange-rate conversion is performed.
- **Number grouping style**: `format_paise()` uses Western comma grouping (`₹1,000,000.00`).
- **Income source editing/deletion UI**: Creating custom income sources is available in Settings; editing/deleting sources is implemented in the service/repository layer but not yet exposed as UI buttons.
- **Charts**: Built with pure Flet layout controls (`ProgressBar`, `Row`, `Container`) rather than `flet-charts` to avoid extra dependencies and ensure consistent rendering across Android, Desktop, and Web.
- **No cloud sync**: Data stays strictly on the device; use CSV export or SQLite backup/restore to transfer data manually.
- **Custom app icon**: No custom `assets/icon.png` is bundled yet; builds currently use Flet's default icon with `#2563EB` adaptive background.

---

## Version Information

- **Product:** PennyTrack
- **Version:** `1.0.0` (Build `1`)
- **Android Package ID:** `com.neeraj.pennytrack`
- **Tested Android Device:** Realme Narzo 70 Turbo (`arm64-v8a`)
- **License:** Not yet specified
