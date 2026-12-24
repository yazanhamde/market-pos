import re
import sqlite3

from database.money import to_fils
from utils.time_utils import jordan_now_str


def get_connection():
    from database.db_setup import get_connection as connect
    return connect()


def ensure_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS debt_customers (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, phone TEXT DEFAULT '')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS debt_entries (
        id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES debt_customers(id),
        cents INTEGER NOT NULL, note TEXT DEFAULT '', created_at TEXT NOT NULL)""")
    if "order_id" not in [r[1] for r in conn.execute("PRAGMA table_info(debt_entries)")]:
        conn.execute("ALTER TABLE debt_entries ADD COLUMN order_id INTEGER")
    if "cash_shift_id" not in [r[1] for r in conn.execute("PRAGMA table_info(debt_entries)")]:
        conn.execute("ALTER TABLE debt_entries ADD COLUMN cash_shift_id INTEGER")


def cash_collected(conn, shift_id):
    return conn.execute("SELECT COALESCE(SUM(-fils), 0) FROM debt_entries WHERE cash_shift_id = ?",
                        (shift_id,)).fetchone()[0] / 1000


def allow_debt_payment(db_path):
    conn = sqlite3.connect(db_path, isolation_level=None)
    try:
        ensure_schema(conn)
        sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'orders'").fetchone()[0]
        if "'دين'" in sql:
            return
        backup = sqlite3.connect(db_path + ".before_debt")
        conn.backup(backup)
        backup.close()
        new_sql, found = re.subn(r"'مختلط'\s*\)", "'مختلط', 'دين')", sql)
        assert found == 1, "شكل جدول الفواتير غير متوقع"
        new_sql = re.sub(r'^CREATE TABLE\s+"?orders"?', "CREATE TABLE orders_new", new_sql)
        extras = [r[0] for r in conn.execute(
            "SELECT sql FROM sqlite_master WHERE tbl_name = 'orders' "
            "AND type IN ('index', 'trigger') AND sql IS NOT NULL")]
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("BEGIN")
        try:
            conn.execute(new_sql)
            conn.execute("INSERT INTO orders_new SELECT * FROM orders")
            conn.execute("DROP TABLE orders")
            conn.execute("ALTER TABLE orders_new RENAME TO orders")
            for extra in extras:
                conn.execute(extra)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()


def charge_order(conn, customer_id, amount, order_id):
    conn.execute("INSERT INTO debt_entries (customer_id, fils, note, created_at, order_id) "
                 "VALUES (?, ?, 'فاتورة', ?, ?)",
                 (customer_id, to_fils(amount), jordan_now_str("%Y-%m-%d %H:%M"), order_id))


def reverse_order(conn, order_id, note="مرتجع فاتورة"):
    ensure_schema(conn)
    conn.execute("INSERT INTO debt_entries (customer_id, fils, note, created_at, order_id) "
                 "SELECT customer_id, -fils, ?, ?, order_id FROM debt_entries "
                 "WHERE order_id = ? AND fils > 0", (note, jordan_now_str("%Y-%m-%d %H:%M"), order_id))


def _run(sql, params=(), write=False):
    conn = get_connection()
    try:
        ensure_schema(conn)
        cur = conn.execute(sql, params)
        rows = [] if write else cur.fetchall()
        conn.commit()
        return rows
    finally:
        conn.close()


def customers():
    return _run("""SELECT c.id, c.name, c.phone, COALESCE(SUM(e.fils), 0) AS fils
                   FROM debt_customers c LEFT JOIN debt_entries e ON e.customer_id = c.id
                   GROUP BY c.id ORDER BY fils DESC, c.name""")


def add_customer(name, phone=""):
    _run("INSERT OR IGNORE INTO debt_customers (name, phone) VALUES (?, ?)", (name, phone), True)


def entries(customer_id):
    return _run("SELECT * FROM debt_entries WHERE customer_id = ? ORDER BY id DESC", (customer_id,))


def add_entry(customer_id, amount, note="", cash_shift_id=None):
    _run("INSERT INTO debt_entries (customer_id, fils, note, created_at, cash_shift_id) "
         "VALUES (?, ?, ?, ?, ?)",
         (customer_id, to_fils(amount), note, jordan_now_str("%Y-%m-%d %H:%M"), cash_shift_id), True)


def shift_is_open(shift_id):
    return bool(_run("SELECT 1 FROM shifts WHERE id = ? AND status = 'مفتوح'", (shift_id,)))


def delete_entry(entry_id):
    _run("DELETE FROM debt_entries WHERE id = ?", (entry_id,), True)
