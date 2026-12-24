from utils.app_info import is_dev_mode
from database import suppliers
from database import money
from database.money import to_fils
from database.db_setup import connect, transaction, log_action
from database import access


def add_expense(shift_id, description, amount, user_id):
    with transaction() as conn:
        conn.execute(
            "INSERT INTO expenses (shift_id, description, amount, user_id) VALUES (?, ?, ?, ?)",
            (shift_id, description, to_fils(amount), user_id)
        )
        log_action(user_id, "إضافة مصروف", f"{description} - {amount}", conn=conn)


def get_or_create_customer(name=None, phone=None):
    name = (name or "").strip()
    phone = (phone or "").strip()
    if not name and not phone:
        return None
    with transaction() as conn:
        row = None
        if phone:
            row = conn.execute("SELECT * FROM customers WHERE phone = ?", (phone,)).fetchone()
        if row:
            if name and name != row["name"]:
                conn.execute("UPDATE customers SET name = ? WHERE id = ?", (name, row["id"]))
            return row["id"]
        cur = conn.execute(
            "INSERT INTO customers (name, phone) VALUES (?, ?)",
            (name or None, phone or None)
        )
        customer_id = cur.lastrowid
        return customer_id


def search_customers(query):
    with connect() as conn:
        like = f"%{query.strip()}%"
        rows = conn.execute(
            "SELECT * FROM customers WHERE name LIKE ? OR phone LIKE ? ORDER BY name",
            (like, like)
        ).fetchall()
        return [money.from_row(r) for r in rows]


def get_setting(key, default=""):
    with connect() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key, value):
    if access.role == "cashier" and key not in access.CASHIER_SETTINGS:
        raise PermissionError(f"هاي العملية للمدير فقط: {key}")
    with transaction() as conn:
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))


@access.admin_only
def purge_all_transactions(user_id):
    if not is_dev_mode():
        return False, "مسح بيانات التست متاح بوضع التطوير فقط"
    tables = ["order_items", "orders", "shifts", "expenses", "purchases",
              "inventory_transactions", "product_stock_transactions", "audit_log"]
    try:
        with connect() as conn:
            conn.execute("PRAGMA foreign_keys = OFF")
            with conn:
                for t in tables:
                    conn.execute(f"DELETE FROM {t}")
                    conn.execute(f"DELETE FROM sqlite_sequence WHERE name='{t}'")
                conn.execute("UPDATE debt_entries SET cash_shift_id = NULL")
                suppliers.ensure_schema(conn)
                conn.execute("UPDATE supplier_entries SET cash_shift_id = NULL")
                log_action(user_id, "تصفير بيانات التست", "تم مسح جميع الفواتير والشفتات والتقارير", conn)
        with connect() as conn:
            conn.execute("VACUUM")
        return True, "تم تصفير جميع بيانات التست بنجاح"
    except Exception as e:
        return False, f"خطأ أثناء التصفير: {e}"
