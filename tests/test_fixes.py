import pytest
from database import db_setup, data_access as d, debts
from utils import printer


@pytest.fixture
def shop(tmp_path, monkeypatch):
    monkeypatch.setattr(db_setup, "DB_PATH", str(tmp_path / "t.db"))
    db_setup.create_database()
    d.add_category("c")
    d.add_product(d.get_categories()[0]["id"], "حليب", 1.0, 0.6, "111", 16, 1, 10)
    pid = d.get_all_products_flat()[0]["id"]
    return d.open_shift(1, 0), pid


def line(pid, qty):
    return {"product_id": pid, "name": "حليب", "quantity": qty, "unit_price": 1.0,
            "line_total": float(qty), "tax_percent": 16}


def test_cannot_oversell_even_across_lines(shop):
    shift, pid = shop
    with pytest.raises(d.InsufficientStockError):
        d.create_order(shift, 1, [line(pid, 6), line(pid, 5)])
    assert d.get_tracked_quantity(pid) == 10
    assert d.get_all_orders() == []


@pytest.mark.parametrize("returned_first", [False, True])
def test_cancel_or_return_clears_debt_once(shop, returned_first):
    shift, pid = shop
    debts.add_customer("سامي")
    customer = debts.customers()[0]["id"]
    order = d.create_order(shift, 1, [line(pid, 3)], payment_method="دين", debt_customer_id=customer)[0]
    if returned_first:
        assert d.return_order(order, 1)[0]
    assert d.cancel_order(order, 1, "غلط")[0] is not returned_first
    assert debts.customers()[0]["fils"] == 0
    assert d.get_tracked_quantity(pid) == 10


def test_closed_shift_invoice_is_protected(shop):
    shift, pid = shop
    order = d.create_order(shift, 1, [line(pid, 1)], cash_paid=1.16)[0]
    d.close_shift(shift, 1.16, 1)
    assert not d.cancel_order(order, 1, "غلط")[0]
    assert d.get_order_with_items(order)


def test_receipt_has_totals_and_prints_as_image(qapp):
    order = {"order_number": "1", "created_at": "x", "subtotal": 1, "tax_amount": .16,
             "total_amount": 1.16, "discount_amount": 0, "payment_method": "كاش",
             "items": [{"product_name_snapshot": "حليب", "quantity": 1, "line_total": 1}]}
    text = printer.build_receipt_text(order)
    assert "المجموع الفرعي" in text and "الضريبة" in text
    assert b"\x1dv0\x00" in printer._build_escpos_bytes(text)


@pytest.fixture(scope="session")
def qapp():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.instance() or QGuiApplication([])
