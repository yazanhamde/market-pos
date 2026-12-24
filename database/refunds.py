def counted(alias="orders"):
    return (f"({alias}.status = 'مكتملة' OR ({alias}.status = 'مرتجعة' AND "
            f"{alias}.refund_shift_id IS NOT NULL AND {alias}.refund_shift_id != {alias}.shift_id))")


def cash_refunded(conn, shift_id):
    return conn.execute(
        "SELECT COALESCE(SUM(cash_paid), 0) FROM orders "
        "WHERE status = 'مرتجعة' AND refund_shift_id = ? AND shift_id != ?",
        (shift_id, shift_id)).fetchone()[0] / 1000


def ensure_schema(conn):
    if "refund_shift_id" not in [r[1] for r in conn.execute("PRAGMA table_info(orders)")]:
        conn.execute("ALTER TABLE orders ADD COLUMN refund_shift_id INTEGER")
