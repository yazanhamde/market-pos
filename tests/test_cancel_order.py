import pytest
from PySide6.QtWidgets import QInputDialog

from conftest import line, sell
from database import access, data_access as d, debts
from ui.all_invoices_dialog import AllInvoicesDialog


def test_second_cancel_does_not_restock_again(shop):
    debts.add_customer("سامي")
    debtor = debts.customers()[0]["id"]
    order = sell(shop, line(shop["milk"], 2), payment_method="دين", debt_customer_id=debtor)
    assert d.cancel_order(order, 1, "غلط")[0]
    assert not d.cancel_order(order, 1, "غلط")[0]
    assert d.get_tracked_quantity(shop["milk"]) == 10
    assert len(debts.entries(debtor)) == 2


def test_returned_order_cannot_be_cancelled(shop):
    order = sell(shop, line(shop["milk"], 2))
    assert d.return_order(order, 1)[0]
    assert not d.cancel_order(order, 1, "غلط")[0]
    assert d.get_tracked_quantity(shop["milk"]) == 10
    assert d.get_order_with_items(order)["status"] == "مرتجعة"


def test_cancelled_invoice_stays_listed_with_reason_and_admin(shop, dialogs, monkeypatch):
    order = sell(shop, line(shop["milk"], 2))
    screen = AllInvoicesDialog(shop["admin"])
    screen.table.setCurrentCell(0, 0)
    assert screen.table.selectedIndexes()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("زبون غيّر رأيه", True))
    screen._cancel_selected()
    row = d.get_all_orders()[0]
    assert (row["status"], row["reason"], row["actor_name"]) == ("ملغاة", "زبون غيّر رأيه", "مدير النظام")
    assert screen.table.item(0, 8).text() == "زبون غيّر رأيه"
    assert d.get_order_with_items(order)["actor_name"] == "مدير النظام"
    assert d.get_tracked_quantity(shop["milk"]) == 10


def test_reason_is_required_and_cashier_cannot_cancel(shop, monkeypatch):
    order = sell(shop)
    assert not d.cancel_order(order, 1, "  ")[0]
    monkeypatch.setattr(access, "role", "cashier")
    with pytest.raises(PermissionError):
        d.cancel_order(order, 1, "غلط")
    assert not hasattr(d, "hard_delete_order")
