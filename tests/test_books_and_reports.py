import pytest
from database import data_access as d, debts, extra_reports as q, suppliers
from conftest import line, sell


def test_debt_ledger_and_cash_collection(shop):
    debts.add_customer("سامي", "079")
    customer = debts.customers()[0]["id"]
    order = sell(shop, line(shop["milk"], 4), payment_method="دين", debt_customer_id=customer)
    assert debts.customers()[0]["fils"] == 4000
    debts.add_entry(customer, -1.5, "كاش", shop["shift"])
    assert d.get_shift_detail(shop["shift"])["debt_cash"] == 1.5
    today = d.jordan_today_str()
    assert q.debt_summary(today, today)[0][2:5] == (2.5, 4.0, 1.5)
    assert q.payment_methods(today, today)[0][4] == 4.0
    d.return_order(order, 1)
    assert debts.customers()[0]["fils"] == -1500
    assert debts.shift_is_open(shop["shift"])
    debts.delete_entry(debts.entries(customer)[0]["id"])
    assert len(debts.entries(customer)) == 2


def test_supplier_visits_and_validation(shop):
    today = d.jordan_today_str()
    from utils.time_utils import jordan_today
    suppliers.save(None, "أ", "مورد", "", [jordan_today().weekday()], "")
    supplier = suppliers.all_suppliers()[0]
    assert suppliers.due_today() and suppliers.day_names(supplier["days"])
    suppliers.mark_arrived(supplier["id"])
    assert not suppliers.due_today()
    assert suppliers.all_suppliers()[0]["last_visit"] == today
    for total, paid in ((0, 0), (5, 6), (5, -1)):
        with pytest.raises(ValueError):
            suppliers.add_invoice(supplier["id"], total, paid)
    suppliers.save(supplier["id"], "ب", "موزع", "1", [0], "n")
    assert suppliers.all_suppliers()[0]["name"] == "ب"
    suppliers.delete_last_entry(supplier["id"])


def test_expenses_audit_and_dead_stock(shop):
    d.add_expense(shop["shift"], "كهربا", 2.5, 1)
    today = d.jordan_today_str()
    row = q.expenses(today, today)[0]
    assert row[2:4] == ("كهربا", 2.5)
    assert q.open_shift_id() == shop["shift"]
    assert not q.shift_closed("expenses", "shift_id", row[0])
    d.close_shift(shop["shift"], 17.5, 1)
    assert q.shift_closed("expenses", "shift_id", row[0]) and q.open_shift_id() is None
    q.delete_expense(row[0])
    assert q.expenses(today, today) == []
    assert q.audit(today, today)
    assert q.dead_stock("2000-01-01") == []
    assert sorted(r[1] for r in q.dead_stock("2999-01-01")) == ["حليب", "خبز"]
