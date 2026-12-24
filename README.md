# Market POS

An offline-first supermarket point-of-sale system with an Arabic (RTL) interface, built for 64-bit Windows 10 (1809+) and Windows 11.

**Stack:** Python 3.13 · PySide6 · SQLite · ESC/POS

## Features

### Sales
- Categories and products, search by name, barcode scanning (multiple barcodes per product), weighing-scale barcodes, product options and add-ons
- Manual sale for unregistered items, per-product tax, item discounts (manager password required)
- Cash, card (recorded as a payment method) or customer credit
- Hold and resume invoices, on-screen keyboard for touch screens
- ESC/POS receipt printing (rendered as an image) and cash drawer support, with a simulation mode when no printer is configured

### Returns and cancellations
- **Returns:** cashiers can return invoices from their own open shift only; managers can return any invoice
- **Cancellation (manager only):** for a completed invoice in an open shift, with a mandatory reason. The invoice stays on record with the reason and the manager's name

### Management
- Products and stock, users, settings, customer debt ledger, expenses
- Suppliers: visit days, balances and daily reminders
- Reports: daily, monthly, shifts, payment methods, returns, profit and loss, expenses, debts, stock, stock sales, slow-moving items and audit log, with Excel export
- Dark mode

## Getting started

```bash
pip install -r requirements.txt
python main.py
```

First login is `admin` / `admin123`. The app forces a password change on that first login. Managers add cashiers from the users screen.

### Tests

```bash
pip install -r requirements-dev.txt
pytest
```

### Building the executable

Run `build_exe.bat` (Python 3.13), then copy the **whole** `dist\market_pos` folder to the target machine.

## Roles

| Role | Access |
|---|---|
| Cashier | Opens a shift and sells. Management buttons require the manager's password |
| Manager | Management screen only, with no selling and no shift |

After 5 wrong passwords, login (or manager approval) is locked for 60 seconds. Attempts are written to the audit log.

## Keyboard shortcuts

| Key | Action | Key | Action |
|---|---|---|---|
| F1 | Search | F7 | Return |
| F2 | Manual sale | F8 | Hold invoice |
| F3 | Cash | F9 | Held invoices |
| F4 | Card | F10 | Reprint |
| F5 | My invoices | F11 | Shortcut list |
| F6 | Open drawer | Esc | Clear cart |

## Data

The database is stored at `%APPDATA%\market_pos\supermarket_pos.db`, with logs in the `logs\` folder next to it.

**Money is stored as integers in fils** (1 JOD = 1000 fils). Input, calculation and display use three decimal places (for example, 0.125). Cash amounts are not automatically rounded to the nearest coin.

The database is migrated automatically at startup, after a backup is saved to `backups\premigration\`.

> **Warning:** do not run an older version of the app on a migrated database. Amounts would appear multiplied by 1000.

## Backups

- **When:** on the first run of each day, at every shift close, and from the "Back up now" button in settings
- **Where:** `backups\` (last 60 copies), plus an external folder (USB or second disk) if one is configured
- **On failure:** a warning appears at shift close and stays visible to the manager until a backup succeeds

**Restore:** close all shifts, then use Settings → Restore backup. The app validates the file, saves the current state to `backups\prerestore\`, then replaces the database.

**If the app does not start:** close it, move `supermarket_pos.db`, `supermarket_pos.db-wal` and `supermarket_pos.db-shm` to another folder, then copy a backup file in their place and name it `supermarket_pos.db`.

## Data wipe

The reports, products and all-invoices screens include wipe buttons. They require the manager's password, are blocked while a shift is open, and take a backup first. Wiping reports or everything also clears the audit log.

## Project structure

```
main.py
database/   schema, migrations, money handling, data access, domain modules
ui/         PySide6 screens and dialogs
utils/      backup, printer, cash drawer, scale, Excel export
tests/
```

## Limitations

- No UI for recipes, tables or loyalty points. The database tables exist, and raw-material deduction works at the data level only
- Printer and cash drawer are not yet verified on physical hardware. See `WINDOWS_TESTING_CHECKLIST.md`
