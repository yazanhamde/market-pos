import pytest
from database import access, data_access as d, db_setup
from conftest import line, sell


def test_default_admin_login_and_wrong_password():
    user = d.verify_login("admin", "admin123")
    assert user["role"] == "admin" and user["must_change_password"] == 1
    assert d.verify_login("admin", "x") is None
    assert d.verify_login("nobody", "admin123") is None


def test_admin_password_counts_only_after_change():
    assert not d.verify_admin_password("admin123")
    d.change_password(1, "secret9")
    assert d.verify_admin_password("secret9") and not d.verify_admin_password("admin123")


def test_old_sha256_hash_is_upgraded_on_login():
    import hashlib
    conn = db_setup.get_connection()
    conn.execute("UPDATE users SET password_hash = ?, password_salt = 's'",
                 (hashlib.sha256(b"admin123s").hexdigest(),))
    conn.commit()
    conn.close()
    assert d.verify_login("admin", "admin123")["password_hash"].startswith("pbkdf2$")


def test_user_lifecycle():
    d.add_user("سليم", "salim", "1234x", "cashier", 1)
    user = d.get_all_users()[-1]
    assert d.username_exists("salim") and not d.username_exists("salim", user["id"])
    d.update_user(user["id"], "سليم ٢", "cashier", 1)
    d.set_user_active(user["id"], 0, 1)
    assert d.verify_login("salim", "1234x") is None
    d.set_user_active(user["id"], 1, 1)
    d.admin_reset_password(user["id"], "new123", 1)
    assert d.verify_login("salim", "new123")["must_change_password"] == 1
    d.delete_user(user["id"], 1)
    assert not d.username_exists("salim") and d.get_user_by_id(user["id"])["is_active"] == 0


def test_product_edit_search_and_categories(shop):
    d.update_product_price(shop["bread"], 0.75, 1)
    d.update_product(shop["bread"], "خبز أسمر", 0.8, 0.4, shop["category"], "222", 1, tax_percent=4)
    found = d.search_products_by_name("أسمر")[0]
    assert (found["base_price"], found["tax_percent"]) == (0.8, 4)
    d.set_product_active(shop["bread"], 0, 1)
    assert d.search_products_by_name("أسمر") == []
    d.update_category(shop["category"], "عصير")
    d.set_category_active(shop["category"], 0)
    assert d.get_categories() == [] and d.get_categories(False)[0]["name"] == "عصير"


def test_barcodes(shop):
    assert d.add_product_barcode(shop["milk"], " 999 ", "فراولة") is True
    assert d.get_product_by_barcode("999")[0]["id"] == shop["milk"]
    assert isinstance(d.add_product_barcode(shop["bread"], "999"), str)
    assert isinstance(d.add_product_barcode(shop["bread"], "111"), str)
    assert isinstance(d.add_product_barcode(shop["bread"], "  "), str)
    d.delete_product_barcode(d.get_product_barcodes(shop["milk"])[0]["id"])
    assert d.get_product_by_barcode("999") == []


def test_option_groups(shop):
    group = d.add_option_group(shop["milk"], "الحجم")
    d.add_option_value(group, "كبير", 0.5)
    options = d.get_product_options(shop["milk"])
    assert options[0]["values"][0]["extra_price"] == 0.5
    d.delete_option_value(options[0]["values"][0]["id"])
    d.delete_option_group(group)
    assert d.get_product_options(shop["milk"]) == []


def test_stock_status_report_and_delete_rules(shop):
    with pytest.raises(d.ProductInStockError):
        d.delete_product(shop["milk"])
    for qty, color in ((0, "red"), (3, "yellow"), (4, "green")):
        d.set_product_quantity(shop["milk"], qty, 1)
        assert d.get_inventory_report()[0]["stock_color"] == color
        assert d.get_product_stock_status({"track_quantity": 1, "quantity": qty}) == color
    assert d.get_product_stock_status({"track_quantity": 0}) is None
    d.set_product_quantity(shop["milk"], 0, 1)
    d.delete_product(shop["milk"], 1)
    assert d.get_tracked_quantity(shop["milk"]) is None


def test_order_updates_stock_and_return_restores_it(shop):
    order = sell(shop, line(shop["milk"], 3, tax=16))
    assert d.get_tracked_quantity(shop["milk"]) == 7
    saved = d.get_order_with_items(order)
    assert (saved["subtotal"], saved["tax_amount"], saved["total_amount"]) == (3.0, 0.48, 3.48)
    assert d.get_order_by_number(saved["order_number"])["id"] == order
    assert d.return_order(order, 1, "تالف")[0]
    assert d.get_tracked_quantity(shop["milk"]) == 10
    assert not d.return_order(order, 1)[0]
    assert not d.return_order(9999, 1)[0]


def test_cancel_order_restores_stock(shop):
    order = sell(shop, line(shop["milk"], 2))
    d.cancel_order(order, 1, "غلط")
    assert d.get_tracked_quantity(shop["milk"]) == 10
    assert d.get_order_with_items(order)["status"] == "ملغاة"
    assert not d.return_order(order, 1)[0]
    d.cancel_order(9999, 1, "")


def test_recipe_consumes_and_restores_raw_material(shop):
    conn = db_setup.get_connection()
    conn.execute("INSERT INTO inventory_items (id, name, current_quantity) VALUES (1, 'سكر', 100)")
    conn.execute("INSERT INTO product_recipe (product_id, inventory_item_id, quantity_used) VALUES (?, 1, 5)",
                 (shop["bread"],))
    conn.commit()
    conn.close()

    def stock():
        c = db_setup.get_connection()
        value = c.execute("SELECT current_quantity FROM inventory_items").fetchone()[0]
        c.close()
        return value

    first = sell(shop, line(shop["bread"], 2))
    assert stock() == 90
    d.return_order(first, 1)
    second = sell(shop, line(shop["bread"], 1))
    assert d.cancel_order(second, 1, "غلط")[0]
    assert stock() == 100


def test_cashier_returns_only_own_open_shift(shop):
    d.add_user("ك", "k", "1234x", "cashier")
    cashier = d.get_all_users()[-1]["id"]
    order = sell(shop)
    assert not d.return_order(order, cashier)[0]


def test_shift_resume_and_today_stats(shop):
    sell(shop)
    assert d.get_open_shift(1)["id"] == shop["shift"]
    assert d.get_today_sales_for_user(1) == {"orders_count": 1, "total_sales": 1.0}
    d.add_expense(shop["shift"], "أكياس", 3, 1)
    result = d.close_shift(shop["shift"], 18, 1)
    assert (result["expected"], result["difference"]) == (18, 0)
    assert d.get_resumable_shift_today(1)["id"] == shop["shift"]
    d.resume_shift(shop["shift"], 1)
    assert d.get_open_shift(1)["closing_cash_expected"] is None


def test_reports(shop):
    sell(shop, line(shop["milk"], 2), payment_method="شبكة", card_paid=2.0)
    sell(shop, line(shop["bread"], 1, 0.5, name="خبز"))
    today = d.jordan_today_str()
    year, month = map(int, today.split("-")[:2])
    assert d.get_daily_report(today)["total_sales"] == 2.5
    assert d.get_daily_report(today, 1)["orders_count"] == 2
    assert d.get_monthly_report(year, month)["total_sales"] == 2.5
    assert d.get_monthly_report(year, month, 31, 1, 1)["orders_count"] == 2
    profit = d.get_profit_loss_report(today, today)
    assert (profit["revenue"], profit["cost"], profit["net_profit"]) == (2.5, 1.5, 1.0)
    shift = d.get_shifts_report(today, today, 1)[0]
    assert (shift["cash_total"], shift["network_total"]) == (0.5, 2.0)
    assert d.get_shift_detail(9999) is None
    assert len(d.get_shift_item_summary(shop["shift"])) == 2
    assert len(d.get_recent_orders(shift_id=shop["shift"])) == 2
    assert len(d.get_orders_for_shift(shop["shift"])) == 2
    assert len(d.get_orders_for_shift(shop["shift"], 1)) == 2
    assert len(d.get_all_orders(today, today, "مكتملة")) == 2


def test_cost_is_frozen_at_sale_time(shop):
    sell(shop)
    d.update_product(shop["milk"], "حليب", 1.0, 0.9, shop["category"])
    today = d.jordan_today_str()
    assert d.get_profit_loss_report(today, today)["cost"] == 0.6


def test_returned_report(shop):
    d.return_order(sell(shop), 1, "سبب")
    today = d.jordan_today_str()
    assert d.get_returned_orders_report(today, today, 1)[0]["return_reason"] == "سبب"


def test_customers_and_settings(shop):
    assert d.get_or_create_customer("", " ") is None
    first = d.get_or_create_customer("رامي", "0790")
    assert d.get_or_create_customer("رامي ح", "0790") == first
    d.set_setting("store_name", "x")
    assert d.get_setting("store_name") == "x" and d.get_setting("no", "def") == "def"


def test_quick_sale_product_is_created_once(shop):
    assert d.get_quick_sale_product() == d.get_quick_sale_product()


def test_purge_only_in_dev_mode(shop, monkeypatch):
    sell(shop)
    assert not d.purge_all_transactions(1)[0]
    monkeypatch.setenv("MARKET_POS_DEV", "1")
    ok, message = d.purge_all_transactions(1)
    assert ok, message
    assert d.get_all_orders() == [] and d.get_all_products_flat()


def test_cashier_is_blocked_from_admin_functions(monkeypatch):
    monkeypatch.setattr(access, "role", "cashier")
    for call in (lambda: d.add_category("x"), lambda: d.delete_product(1),
                 lambda: d.set_setting("store_name", "x"), lambda: d.cancel_order(1, 1, "x")):
        with pytest.raises(PermissionError):
            call()
    d.set_setting("dark_mode", "1")
