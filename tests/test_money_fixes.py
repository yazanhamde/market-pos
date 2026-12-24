import pytest
from database import db_setup, data_access as d, access
from database.totals import invoice_totals


@pytest.fixture
def products(tmp_path, monkeypatch):
    monkeypatch.setattr(db_setup, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(access, "role", None)
    db_setup.create_database()
    d.add_category("c")
    category = d.get_categories()[0]["id"]
    for name in ("A", "B"):
        d.add_product(category, name, 0.35, 0.2, tax_percent=16)
    return [p["id"] for p in d.get_products_by_category(category)]


def cart(ids):
    return [dict(product_id=i, name="x", quantity=1, unit_price=0.35, line_total=0.35, tax_percent=16)
            for i in ids]


def sell(shift, ids):
    total = invoice_totals(cart(ids))[2]
    return d.create_order(shift, 1, cart(ids), cash_paid=total, amount_tendered=total)


def test_screen_total_is_saved_total(products):
    shift = d.open_shift(1, 0)
    _, _, saved, change = sell(shift, products)
    assert saved == invoice_totals(cart(products))[2] == 0.812 and change == 0


def test_return_while_shift_open(products):
    shift = d.open_shift(1, 10)
    order = sell(shift, products)[0]
    assert d.return_order(order, 1)[0]
    result = d.close_shift(shift, 10, 1)
    assert result["expected"] == 10 and result["refund_cash"] == 0


def test_return_from_closed_shift(products):
    old = d.open_shift(1, 10)
    order = sell(old, products)[0]
    d.close_shift(old, 10.812, 1)
    new = d.open_shift(1, 10)
    assert d.return_order(order, 1)[0]
    detail = d.get_shift_detail(old)
    assert detail["summary"]["cash_total"] == pytest.approx(0.812)
    result = d.close_shift(new, 9.188, 1)
    assert result["refund_cash"] == pytest.approx(0.812)
    assert result["difference"] == pytest.approx(0)
    assert not d.cancel_order(order, 1, "غلط")[0]


def test_return_with_no_open_shift(products):
    old = d.open_shift(1, 10)
    order = sell(old, products)[0]
    d.close_shift(old, 10.812, 1)
    ok, message = d.return_order(order, 1)
    assert ok and "برّا الدرج" in message
    assert d.get_shift_detail(old)["summary"]["cash_total"] == pytest.approx(0.812)


def test_deleted_product_stays_in_category_report(products):
    sell(d.open_shift(1, 0), products)
    d.delete_product(products[0])
    today = d.jordan_today_str()
    report = d.get_inventory_sales_report(today, today)
    assert report["grand_total_amount"] == pytest.approx(0.70)
    assert "أصناف محذوفة" in [c["category_name"] for c in report["categories"]]
