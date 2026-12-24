import os
import sqlite3
import sys

import openpyxl
import pytest
from database import data_access as d
from utils import app_info, backup, cash_drawer, printer, scale, time_utils
from utils.excel_export import export_rows_to_excel


def test_backup_is_readable_and_marks_today():
    assert backup.should_backup_today()
    path = backup.run_backup()
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT username FROM users").fetchone() == ("admin",)
    assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    conn.close()
    assert not backup.should_backup_today()


def test_backup_keeps_last_60():
    os.makedirs(backup.BACKUP_DIR, exist_ok=True)
    for i in range(65):
        open(os.path.join(backup.BACKUP_DIR, f"{app_info.BACKUP_PREFIX}2000-{i:03d}.db"), "w").close()
    newest = backup.run_backup()
    assert len([f for f in os.listdir(backup.BACKUP_DIR) if f.endswith(".db")]) == 60 and os.path.exists(newest)


def test_excel_export(tmp_path):
    path = str(tmp_path / "r.xlsx")
    ok, _ = export_rows_to_excel(path, "تقرير", ["أ", "ب"], [("x", 1.5)], [("مجموع", 1.5)])
    sheet = openpyxl.load_workbook(path).active
    assert ok and sheet["B1"].value == 1.5 and sheet["A3"].value == "أ" and sheet["B4"].value == 1.5
    assert not export_rows_to_excel(str(tmp_path / "no" / "r.xlsx"), "", ["a"], [])[0]


def test_drawer_without_printer_reports_why():
    assert cash_drawer.open_cash_drawer() is False and cash_drawer.last_error


def test_drawer_uses_printer_or_port(monkeypatch):
    sent = []
    monkeypatch.setattr(printer, "_print_via_windows_spooler", lambda n, b: sent.append((n, b)))
    assert cash_drawer.open_cash_drawer(printer_name="P")
    assert sent == [("P", cash_drawer.ESC_POS_OPEN_DRAWER)]
    assert not cash_drawer.open_cash_drawer(printer_port="NOPORT")


def test_printer_simulation_success_and_failure(monkeypatch):
    assert printer.print_raw_text("x")[0]
    sent = []
    monkeypatch.setattr(printer, "_print_via_windows_spooler", lambda n, b: sent.append(b))
    assert printer.print_raw_text("مرحبا", printer_name="P")[0] and sent[0].startswith(printer.CMD_INIT)
    assert not printer.print_raw_text("x", printer_port="NOPORT")[0]
    if sys.platform != "win32":
        assert printer.list_windows_printers() == []


def test_receipt_shows_discounts_tax_and_change():
    order = {"order_number": "7", "subtotal": 2, "discount_amount": 0.5, "tax_amount": 0.24,
             "total_amount": 1.74, "payment_method": "كاش", "amount_tendered": 2, "change_due": 0.26,
             "items": [{"product_name_snapshot": "x", "quantity": 1, "line_total": 2,
                        "options_snapshot": "كبير", "line_discount_amount": 0.1,
                        "tax_percent": 16, "tax_amount": 0.24}]}
    text = printer.build_receipt_text(order)
    for part in ("1.74", "0.26", "كبير", "-0.50", "16.0%"):
        assert part in text


def test_scale_format_validation():
    assert scale.validate_format(scale.DEFAULT_FORMAT)
    assert not scale.validate_format("IIIWWW")
    assert scale.parse_scale("abc", scale.DEFAULT_FORMAT) is None


def test_jordan_time_offset_is_limited():
    base = time_utils.jordan_now()
    assert base.utcoffset().total_seconds() == 3 * 3600
    d.set_setting("time_offset_minutes", "30")
    assert (time_utils.jordan_now() - base).total_seconds() > 29 * 60
    d.set_setting("time_offset_minutes", "500")
    assert (time_utils.jordan_now() - base).total_seconds() < 60
    d.set_setting("time_offset_minutes", "abc")
    assert time_utils.jordan_timestamp_str()


@pytest.mark.parametrize("platform,env,expected", [
    ("win32", "APPDATA", "W"), ("linux", "XDG_DATA_HOME", "L")])
def test_data_dir(monkeypatch, platform, env, expected):
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setenv(env, expected)
    assert app_info.get_base_data_dir() == expected
