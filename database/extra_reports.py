import sqlite3
from database import debts
from database.db_setup import get_connection, transaction


def ensure_unit_cost(db_path):
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            if "unit_cost" not in [r[1] for r in conn.execute("PRAGMA table_info(order_items)")]:
                conn.execute("ALTER TABLE order_items ADD COLUMN unit_cost REAL")
                conn.execute("UPDATE order_items SET unit_cost = "
                             "(SELECT cost_price FROM products WHERE id = order_items.product_id)")
            conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_order_items_cost AFTER INSERT ON order_items
                BEGIN UPDATE order_items SET unit_cost =
                (SELECT cost_price FROM products WHERE id = NEW.product_id) WHERE id = NEW.id; END""")
    finally:
        conn.close()


def _query(sql, params=()):
    conn = get_connection()
    try:
        return [tuple(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def expenses(date_from, date_to):
    return _query("""SELECT e.id, e.created_at, e.description, ROUND(e.amount / 1000.0, 3), u.full_name
        FROM expenses e LEFT JOIN users u ON u.id = e.user_id
        WHERE date(e.created_at) BETWEEN ? AND ? ORDER BY e.id DESC""", (date_from, date_to))


def delete_expense(expense_id):
    with transaction() as conn:
        conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))


def debt_summary(date_from, date_to):
    debts.customers()
    return _query("""SELECT c.name, c.phone,
        ROUND(COALESCE(SUM(e.fils), 0) / 1000.0, 3),
        ROUND(COALESCE(SUM(CASE WHEN e.fils > 0 AND substr(e.created_at,1,10) BETWEEN :date_from AND :date_to
              THEN e.fils END), 0) / 1000.0, 3),
        ROUND(COALESCE(SUM(CASE WHEN e.fils < 0 AND substr(e.created_at,1,10) BETWEEN :date_from AND :date_to
              THEN -e.fils END), 0) / 1000.0, 3),
        COALESCE(MAX(CASE WHEN e.fils < 0 THEN substr(e.created_at,1,10) END), 'ما دفع')
        FROM debt_customers c LEFT JOIN debt_entries e ON e.customer_id = c.id
        GROUP BY c.id ORDER BY 3 DESC""", {"date_from": date_from, "date_to": date_to})


def payment_methods(date_from, date_to):
    return _query("""SELECT date(created_at), COUNT(*), ROUND(SUM(cash_paid) / 1000.0, 3), ROUND(SUM(card_paid) / 1000.0, 3),
        ROUND(SUM(CASE WHEN payment_method = 'دين' THEN total_amount ELSE 0 END) / 1000.0, 3),
        ROUND(SUM(total_amount) / 1000.0, 3)
        FROM orders WHERE status = 'مكتملة' AND date(created_at) BETWEEN ? AND ?
        GROUP BY 1 ORDER BY 1 DESC""", (date_from, date_to))


def dead_stock(since):
    return _query("""SELECT c.name, p.name,
        CASE WHEN p.track_quantity = 1 THEN p.quantity ELSE '-' END,
        COALESCE((SELECT MAX(date(o.created_at)) FROM order_items i JOIN orders o ON o.id = i.order_id
                  WHERE i.product_id = p.id AND o.status = 'مكتملة'), 'ما انباع')
        FROM products p JOIN categories c ON c.id = p.category_id
        WHERE p.is_active = 1 AND date(p.created_at) < :since AND NOT EXISTS
          (SELECT 1 FROM order_items i JOIN orders o ON o.id = i.order_id
           WHERE i.product_id = p.id AND o.status = 'مكتملة' AND date(o.created_at) >= :since)
        ORDER BY 4, 2""", {"since": since})


def audit(date_from, date_to):
    return _query("""SELECT a.created_at, COALESCE(u.full_name, '-'), a.action_type, a.details
        FROM audit_log a LEFT JOIN users u ON u.id = a.user_id
        WHERE date(a.created_at) BETWEEN ? AND ? ORDER BY a.id DESC""", (date_from, date_to))


def ensure_stock_schema(db_path):
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'product_purchases'").fetchone() \
                    and not conn.execute("SELECT 1 FROM product_purchases").fetchone():
                conn.execute("DROP TABLE product_purchases")
    finally:
        conn.close()


def open_shift_id():
    rows = _query("SELECT id FROM shifts WHERE status = 'مفتوح' ORDER BY id DESC LIMIT 1")
    return rows[0][0] if rows else None


def shift_closed(table, column, row_id):
    return bool(_query(f"SELECT 1 FROM {table} t JOIN shifts s ON s.id = t.{column} "
                       "WHERE t.id = ? AND s.status = 'مقفول'", (row_id,)))


