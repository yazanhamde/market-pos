import logging
import re

logger = logging.getLogger("market_pos.migrations")

REAL_COLUMNS = {
    "products": ("base_price", "cost_price"),
    "option_values": ("extra_price",),
    "shifts": ("opening_cash", "closing_cash_expected", "closing_cash_actual", "cash_difference"),
    "orders": ("subtotal", "discount_amount", "tax_amount", "total_amount", "cash_paid", "card_paid",
               "amount_tendered", "change_due"),
    "order_items": ("unit_price", "tax_amount", "line_total", "line_discount_value",
                    "line_discount_amount", "unit_cost"),
    "expenses": ("amount",),
    "purchases": ("total_cost",),
}
QIRSH_TABLES = ("debt_entries", "supplier_entries")


def _expression(column):
    converted = f"CAST(ROUND({column} * 1000) AS INTEGER)"
    if column == "line_discount_value":
        return f"CASE WHEN line_discount_type = 'fixed' THEN {converted} ELSE {column} END"
    return converted


def _total(conn, table, column):
    where = " WHERE line_discount_type = 'fixed'" if column == "line_discount_value" else ""
    return conn.execute(f"SELECT COUNT(*), COALESCE(SUM({column}), 0) FROM {table}{where}").fetchone()


def _rebuild(conn, table, money):
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()[0]
    new_sql, named = re.subn(rf'^CREATE TABLE\s+"?{table}"?', f"CREATE TABLE {table}_fils", sql)
    assert named == 1, f"شكل جدول {table} غير متوقع"
    for column in money:
        new_sql, found = re.subn(rf'(\b{column}"?\s+)REAL\b', r"\1INTEGER", new_sql)
        assert found == 1, f"عمود غير متوقع: {table}.{column}"
    columns = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
    select = ", ".join(_expression(c) if c in money else c for c in columns)
    indexes = [r[0] for r in conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL", (table,))]
    sequence = None
    if "AUTOINCREMENT" in sql:
        sequence = conn.execute("SELECT seq FROM sqlite_sequence WHERE name=?", (table,)).fetchone()

    conn.execute(new_sql)
    conn.execute(f"INSERT INTO {table}_fils ({', '.join(columns)}) SELECT {select} FROM {table}")
    conn.execute(f"DROP TABLE {table}")
    conn.execute(f"ALTER TABLE {table}_fils RENAME TO {table}")
    for index in indexes:
        conn.execute(index)
    if sequence:
        conn.execute("DELETE FROM sqlite_sequence WHERE name=?", (table,))
        conn.execute("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", (table, sequence[0]))


def money_to_fils(conn):
    existing = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    tables = {t: c for t, c in REAL_COLUMNS.items() if t in existing}
    before = {(t, c): _total(conn, t, c) for t, cols in tables.items() for c in cols}
    broken_links = len(conn.execute("PRAGMA foreign_key_check").fetchall())

    triggers = conn.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'").fetchall()
    for name, _ in triggers:
        conn.execute(f"DROP TRIGGER {name}")
    for table, money in tables.items():
        _rebuild(conn, table, money)
    for _, sql in triggers:
        conn.execute(sql)

    for (table, column), (count, total) in before.items():
        new_count, new_total = _total(conn, table, column)
        if new_count != count or abs(new_total - total * 1000) >= 1:
            raise RuntimeError(f"مجموع {table}.{column} تغيّر: {total} -> {new_total / 1000}")
        logger.info(f"ترحيل الفلس: {table}.{column} المجموع {total:.3f} = {new_total} فلس")

    for table in QIRSH_TABLES:
        if table in existing:
            count, total = _total(conn, table, "cents")
            conn.execute(f"UPDATE {table} SET cents = cents * 10")
            conn.execute(f"ALTER TABLE {table} RENAME COLUMN cents TO fils")
            assert _total(conn, table, "fils") == (count, total * 10)

    assert len(conn.execute("PRAGMA foreign_key_check").fetchall()) == broken_links
