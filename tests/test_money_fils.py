import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from conftest import line, sell
from database import data_access as d, db_setup, debts, migrations, money, suppliers


def query(path, sql):
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def test_amounts_are_stored_as_integer_fils(shop, db):
    debts.add_customer("سامي")
    debtor = debts.customers()[0]["id"]
    order = sell(shop, line(shop["milk"], 3, tax=16), payment_method="دين", debt_customer_id=debtor)
    d.add_expense(shop["shift"], "أكياس", 0.25, 1)
    assert query(db, "SELECT total_amount, typeof(total_amount) FROM orders") == [(3480, "integer")]
    assert query(db, "SELECT unit_price, line_total, unit_cost FROM order_items") == [(1000, 3000, 600)]
    assert query(db, "SELECT amount FROM expenses") == [(250,)]
    assert query(db, "SELECT fils FROM debt_entries") == [(3480,)]
    assert d.get_order_with_items(order)["total_amount"] == 3.48


OLD = """
INSERT INTO categories (id, name) VALUES (1, 'c');
INSERT INTO products (id, category_id, name, base_price, cost_price) VALUES (1, 1, 'p', 0.35, 0.2);
INSERT INTO shifts (id, user_id, opening_cash, closing_cash_expected) VALUES (1, 1, 20.1, 21.400000000000002);
INSERT INTO orders (id, order_number, shift_id, user_id, subtotal, tax_amount, total_amount, cash_paid)
    VALUES (7, 'A', 1, 1, 1.05, 0.17, 1.22, 1.22);
INSERT INTO order_items (order_id, product_id, product_name_snapshot, quantity, unit_price, line_total,
    line_discount_type, line_discount_value) VALUES (7, 1, 'p', 3, 0.35, 1.05, 'percent', 12.5),
    (7, 1, 'p', 1, 0.35, 0.25, 'fixed', 0.1);
INSERT INTO expenses (amount, description) VALUES (0.1, 'a'), (0.2, 'b');
INSERT INTO debt_customers (id, name) VALUES (1, 'x');
INSERT INTO debt_entries (customer_id, cents, created_at) VALUES (1, 122, 'now');
INSERT INTO supplier_entries (supplier_id, cents, created_at) VALUES (1, 500, 'now');
UPDATE sqlite_sequence SET seq = 50 WHERE name = 'orders';
"""


def make_old_database(monkeypatch, tmp_path, extra=""):
    path = str(tmp_path / "old.db")
    monkeypatch.setattr(db_setup, "DB_PATH", path)
    with monkeypatch.context() as m:
        m.setattr(migrations, "MIGRATIONS", [])
        db_setup.create_database()
    conn = sqlite3.connect(path)
    conn.executescript(OLD + extra)
    conn.close()
    return path


def test_old_data_is_converted_backed_up_and_totals_unchanged(monkeypatch, tmp_path):
    path = make_old_database(monkeypatch, tmp_path)
    db_setup.create_database()
    db_setup.create_database()
    assert query(path, "SELECT base_price, cost_price FROM products") == [(350, 200)]
    assert query(path, "SELECT opening_cash, closing_cash_expected, cash_difference FROM shifts") == \
        [(20100, 21400, None)]
    assert query(path, "SELECT total_amount FROM orders") == [(1220,)]
    assert query(path, "SELECT line_discount_value FROM order_items ORDER BY id") == [(12.5,), (100,)]
    assert query(path, "SELECT SUM(amount) FROM expenses") == [(300,)]
    assert debts.customers()[0]["fils"] == 1220 and suppliers.balances()[1] == 5000
    assert d.get_order_with_items(7)["total_amount"] == 1.22
    assert query(path, "SELECT seq FROM sqlite_sequence WHERE name='orders'") == [(50,)]
    assert query(path, "PRAGMA integrity_check") == [("ok",)]
    assert query(path, "SELECT name FROM sqlite_master WHERE name='trg_order_items_cost'")
    backups = list((tmp_path / "backups" / "premigration").iterdir())
    assert query(str(sorted(backups)[-1]), "SELECT total_amount FROM orders") == [(1.22,)]


def test_failed_check_leaves_old_data_untouched(monkeypatch, tmp_path):
    path = make_old_database(monkeypatch, tmp_path)
    monkeypatch.setattr("database.money_migration._expression", lambda column: column)
    with pytest.raises(RuntimeError):
        db_setup.create_database()
    assert query(path, "SELECT total_amount FROM orders") == [(1.22,)]
    assert query(path, "PRAGMA user_version") == [(2,)]


def test_conversion_rounds_half_up():
    assert money.to_fils(2.8200000000000003) == 2820 and money.to_fils(0.0005) == 1


def test_report_amounts_are_converted_from_fils_once(shop):
    sell(shop, line(shop["milk"], price=2000))
    today = datetime.now(timezone(timedelta(hours=3))).date()
    daily = d.get_daily_report(today.isoformat())
    monthly = d.get_monthly_report(today.year, today.month)

    for report in (daily, monthly):
        for key in ("orders", "top_products"):
            assert [r["total_amount"] for r in report[key]] == [2000]

    other = d.get_monthly_report(today.year, today.month, user_id=shop["admin"]["id"] + 1)
    assert other["top_products"] == []
