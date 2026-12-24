import pytest
from database import db_setup, data_access as d, suppliers, access


@pytest.fixture
def supplier(tmp_path, monkeypatch):
    monkeypatch.setattr(db_setup, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(access, "role", None)
    db_setup.create_database()
    suppliers.save(None, "شركة", "مورد", "", [5], "")
    return suppliers.all_suppliers()[0]["id"]


def test_partial_then_full_payment(supplier):
    suppliers.add_invoice(supplier, 100, 30)
    assert suppliers.balances()[supplier] == 70000
    suppliers.pay(supplier, 20)
    with pytest.raises(ValueError):
        suppliers.pay(supplier, 50.01)
    with pytest.raises(ValueError):
        suppliers.delete(supplier)
    suppliers.pay(supplier, 50)
    assert suppliers.balances()[supplier] == 0
    suppliers.delete(supplier)
    assert suppliers.balances() == {}


def test_drawer_payment_lowers_expected_cash(supplier):
    shift = d.open_shift(1, 100)
    suppliers.add_invoice(supplier, 50, 15, shift_id=shift)
    suppliers.pay(supplier, 10, shift_id=shift)
    suppliers.pay(supplier, 5)
    assert d.get_shift_detail(shift)["supplier_cash"] == 25
    result = d.close_shift(shift, 75, 1)
    assert result["expected"] == 75 and result["difference"] == 0
    suppliers.delete_last_entry(supplier)
    with pytest.raises(ValueError):
        suppliers.delete_last_entry(supplier)
    with pytest.raises(ValueError):
        suppliers.pay(supplier, 1, shift_id=shift)


def test_cashier_cannot_touch_supplier_money(supplier, monkeypatch):
    monkeypatch.setattr(access, "role", "cashier")
    with pytest.raises(PermissionError):
        suppliers.add_invoice(supplier, 10)
