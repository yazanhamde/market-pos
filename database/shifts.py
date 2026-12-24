from database import debts
from database import suppliers
from database import refunds
from database import money
from database.money import to_fils, to_dinar
from database.db_setup import connect, transaction, log_action
from utils.time_utils import jordan_now_str, jordan_today_str


def open_shift(user_id, opening_cash, cashier_name=""):
    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO shifts (user_id, opening_cash, cashier_name) VALUES (?, ?, ?)",
            (user_id, to_fils(opening_cash), cashier_name.strip())
        )
        shift_id = cur.lastrowid
        log_action(user_id, "فتح شِفت", f"opening_cash={opening_cash} cashier_name={cashier_name}", conn=conn)
        return shift_id


def get_open_shift(user_id):
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM shifts WHERE user_id = ? AND status = 'مفتوح' ORDER BY id DESC LIMIT 1",
            (user_id,)
        ).fetchone()
        return money.from_row(row) if row else None


def get_resumable_shift_today(user_id):
    with connect() as conn:
        row = conn.execute("""
            SELECT * FROM shifts
            WHERE user_id = ? AND status = 'مقفول'
              AND date(started_at) = ?
            ORDER BY id DESC LIMIT 1
        """, (user_id, jordan_today_str())).fetchone()
        return money.from_row(row) if row else None


def resume_shift(shift_id, user_id):
    with transaction() as conn:
        conn.execute("""
            UPDATE shifts SET status = 'مفتوح', ended_at = NULL,
            closing_cash_expected = NULL, closing_cash_actual = NULL, cash_difference = NULL
            WHERE id = ?
        """, (shift_id,))
        log_action(user_id, "إكمال شِفت", f"shift_id={shift_id}", conn=conn)
        return shift_id


def get_today_sales_for_user(user_id):
    with connect() as conn:
        orders = conn.execute("""
            SELECT total_amount FROM orders
            WHERE user_id = ? AND date(created_at) = ? AND status = 'مكتملة'
        """, (user_id, jordan_today_str())).fetchall()
        return {
            "orders_count": len(orders),
            "total_sales": sum(to_dinar(o["total_amount"]) for o in orders),
        }


def close_shift(shift_id, closing_cash_actual, user_id):
    with transaction() as conn:
        shift = conn.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()

        sales_cash = conn.execute(
            f"""SELECT COALESCE(SUM(cash_paid), 0) as total FROM orders
               WHERE shift_id = ? AND {refunds.counted()}""",
            (shift_id,)
        ).fetchone()["total"]

        sales_network = conn.execute(
            f"""SELECT COALESCE(SUM(card_paid), 0) as total FROM orders
               WHERE shift_id = ? AND {refunds.counted()}""",
            (shift_id,)
        ).fetchone()["total"]

        expenses_total = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as total FROM expenses WHERE shift_id = ?",
            (shift_id,)
        ).fetchone()["total"]

        debt_cash = debts.cash_collected(conn, shift_id)
        supplier_cash = suppliers.cash_paid(conn, shift_id)
        refund_cash = refunds.cash_refunded(conn, shift_id)
        expected_fils = (shift["opening_cash"] + sales_cash + to_fils(debt_cash) - expenses_total
                         - to_fils(supplier_cash) - to_fils(refund_cash))
        actual_fils = to_fils(closing_cash_actual)
        expected, difference = to_dinar(expected_fils), to_dinar(actual_fils - expected_fils)
        sales_cash, sales_network = to_dinar(sales_cash), to_dinar(sales_network)
        expenses_total = to_dinar(expenses_total)

        conn.execute("""
            UPDATE shifts SET closing_cash_expected = ?, closing_cash_actual = ?,
            cash_difference = ?, ended_at = ?, status = 'مقفول'
            WHERE id = ?
        """, (expected_fils, actual_fils, actual_fils - expected_fils, jordan_now_str(), shift_id))
        log_action(user_id, "إقفال شِفت", f"shift_id={shift_id} difference={difference} network_total={sales_network}", conn=conn)
        return {
            "expected": expected, "actual": closing_cash_actual, "difference": difference,
            "network_total": sales_network, "cash_sales": sales_cash, "expenses_total": expenses_total,
            "debt_cash": debt_cash, "supplier_cash": supplier_cash, "refund_cash": refund_cash,
        }


def get_shift_item_summary(shift_id):
    with connect() as conn:
        rows = conn.execute(f"""
            SELECT oi.product_name_snapshot, SUM(oi.quantity) as total_qty, SUM(oi.line_total) as total_amount
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE o.shift_id = ? AND {refunds.counted('o')}
            GROUP BY oi.product_name_snapshot
            ORDER BY total_amount DESC
        """, (shift_id,)).fetchall()
        return [money.from_row(r) for r in rows]


def get_shift_summary(shift_id):
    with connect() as conn:
        orders = conn.execute(
            f"SELECT * FROM orders WHERE shift_id = ? AND {refunds.counted()}", (shift_id,)
        ).fetchall()
        total_sales = sum(to_dinar(o["total_amount"]) for o in orders)
        return {
            "orders_count": len(orders),
            "total_sales": total_sales,
            "orders": [money.from_row(o) for o in orders]
        }
