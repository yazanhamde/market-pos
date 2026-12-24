import os
import tempfile

_SANDBOX = tempfile.mkdtemp(prefix="market_pos_tests_")
os.environ["APPDATA"] = os.environ["XDG_DATA_HOME"] = _SANDBOX
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("MARKET_POS_PRINTER_PORT", None)
os.environ.pop("MARKET_POS_DEV", None)

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMessageBox

APP = QApplication.instance() or QApplication([])

from database import access, data_access as d, db_setup
from utils import backup


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    path = str(tmp_path / "t.db")
    monkeypatch.setattr(db_setup, "DB_PATH", path)
    monkeypatch.setattr(db_setup, "PBKDF2_ROUNDS", 1000)
    monkeypatch.setattr(backup, "DB_PATH", path)
    monkeypatch.setattr(backup, "BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setattr(access, "role", None)
    db_setup.create_database()
    return path


class Dialogs:

    def __init__(self):
        self.messages, self.texts, self.items = [], [], []
        self.answer = QMessageBox.StandardButton.Yes
        self.save_path = ""

    def said(self, part):
        return any(part in m for m in self.messages)


@pytest.fixture(autouse=True)
def dialogs(monkeypatch):
    box = Dialogs()

    def show(parent, title, text, *args, **kwargs):
        box.messages.append(text)
        return QMessageBox.StandardButton.Ok

    for name in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, name, show)

    def question(parent, title, text, *args, **kwargs):
        box.messages.append(text)
        return box.answer

    monkeypatch.setattr(QMessageBox, "question", question)
    monkeypatch.setattr(QInputDialog, "getText",
                        lambda *a, **k: (box.texts.pop(0), True) if box.texts else ("", False))
    monkeypatch.setattr(QInputDialog, "getItem",
                        lambda *a, **k: (box.items.pop(0), True) if box.items else ("", False))
    monkeypatch.setattr(QInputDialog, "getDouble", lambda *a, **k: (0.0, False))
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Rejected)
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Cancel)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (box.save_path, ""))
    return box


@pytest.fixture
def shop():
    d.add_category("مشروبات")
    category = d.get_categories()[0]["id"]
    d.add_product(category, "حليب", 1.0, 0.6, "111", 16, 1, 10)
    d.add_product(category, "خبز", 0.5, 0.3, "222")
    milk, bread = [p["id"] for p in d.get_all_products_flat()]
    admin = d.get_all_users()[0]
    return {"category": category, "milk": milk, "bread": bread, "admin": admin,
            "shift": d.open_shift(admin["id"], 20)}


def line(product_id, qty=1, price=1.0, tax=0, name="صنف"):
    return {"product_id": product_id, "name": name, "quantity": qty, "unit_price": price,
            "line_total": round(qty * price, 2), "tax_percent": tax}


def sell(shop, *lines, **kwargs):
    lines = lines or (line(shop["milk"]),)
    if kwargs.get("payment_method", "كاش") == "كاش":
        kwargs.setdefault("cash_paid", sum(i["line_total"] for i in lines))
    return d.create_order(shop["shift"], shop["admin"]["id"], list(lines), **kwargs)[0]
