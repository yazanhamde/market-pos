import os

import pytest

from database import access, data_access as d
from ui.shift_screen import CloseShiftScreen
from utils import backup


def test_close_shift_makes_local_and_external_backup(shop, tmp_path, monkeypatch):
    usb = tmp_path / "usb"
    usb.mkdir()
    (usb / "family.db").write_text("x")
    d.set_setting("backup_external_dir", str(usb))
    monkeypatch.setattr(access, "role", "cashier")
    monkeypatch.setattr("ui.shift_screen.print_raw_text", lambda *a, **k: (True, ""))
    CloseShiftScreen(shop["admin"], shop["shift"], lambda: None).do_close()
    assert os.listdir(backup.BACKUP_DIR) and len(os.listdir(usb)) == 2
    assert d.get_setting("backup_error") == ""


def test_missing_external_folder_is_reported_then_cleared(tmp_path, dialogs):
    d.set_setting("backup_external_dir", str(tmp_path / "no_usb"))
    ok, message = backup.backup_now()
    assert not ok and "no_usb" in message and "no_usb" in d.get_setting("backup_error")
    assert os.listdir(backup.BACKUP_DIR) and not (tmp_path / "no_usb").exists()
    d.set_setting("backup_external_dir", "")
    assert backup.backup_now() == (True, "") and d.get_setting("backup_error") == ""


def test_restore_brings_data_back_and_keeps_safety_copy(shop):
    d.close_shift(shop["shift"], 20, 1)
    saved = backup.run_backup()
    d.add_category("بعد النسخة")
    safety = backup.restore_backup(saved, "مدير")
    assert [c["name"] for c in d.get_categories()] == ["مشروبات"]
    assert os.path.exists(safety)
    backup.restore_backup(safety, "مدير")
    assert len(d.get_categories()) == 2


def test_restore_refuses_bad_file_open_shift_and_cashier(shop, tmp_path, monkeypatch):
    saved = backup.run_backup()
    with pytest.raises(ValueError):
        backup.restore_backup(saved)
    d.close_shift(shop["shift"], 20, 1)
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"not a database" * 200)
    with pytest.raises(ValueError):
        backup.restore_backup(str(bad))
    assert d.get_categories()
    monkeypatch.setattr(access, "role", "cashier")
    with pytest.raises(PermissionError):
        backup.restore_backup(saved)
