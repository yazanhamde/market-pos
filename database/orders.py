from database import debts
from database import money
from database.money import to_fils, to_dinar
from database.totals import invoice_totals
from database.db_setup import connect, transaction, log_action
from utils.time_utils import jordan_timestamp_str, jordan_now_str
import uuid
from database import access


class InsufficientStockError(Exception):
    pass


def generate_order_number():
    return jordan_timestamp_str() + "-" + str(uuid.uuid4())[:4]


def create_order(shift_id, user_id, items, discount_amount=0, tax_percent=16,
                  payment_method="كاش", cash_paid=0, card_paid=0,
                  order_type="بالمحل", customer_id=None, table_id=None,
                  amount_tendered=None, debt_customer_id=None):
    subtotal, tax_amount, total_amount, line_taxes = invoice_totals(items, discount_amount)
    for item, item_tax in zip(items, line_taxes):
        item["tax_amount"] = item_tax
        item["tax_percent_snapshot"] = item.get("tax_percent", 0) or 0

    if amount_tendered is None:
        amount_tendered = total_amount
    change_due = round(amount_tendered - total_amount, 3)
    if change_due < 0:
        change_due = 0

    with transaction() as conn:
        wanted = {}
        for item in items:
            wanted[item["product_id"]] = wanted.get(item["product_id"], 0) + item["quantity"]
        for product_id, quantity in wanted.items():
            row = conn.execute("SELECT name, quantity FROM products WHERE id = ? AND track_quantity = 1",
                               (product_id,)).fetchone()
            if row and quantity > row["quantity"] + 1e-9:
                message = f"الكمية المطلوبة من \"{row['name']}\" ({quantity:g}) أكبر من المتوفر ({row['quantity']:g})"
                raise InsufficientStockError(message)

        order_number = generate_order_number()
        cur = conn.execute("""
            INSERT INTO orders (order_number, shift_id, user_id, customer_id, table_id,
                order_type, subtotal, discount_amount, tax_amount, total_amount,
                payment_method, cash_paid, card_paid, amount_tendered, change_due)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (order_number, shift_id, user_id, customer_id, table_id, order_type,
              to_fils(subtotal), to_fils(discount_amount), to_fils(tax_amount), to_fils(total_amount),
              payment_method, to_fils(cash_paid), to_fils(card_paid), to_fils(amount_tendered),
              to_fils(change_due)))
        order_id = cur.lastrowid

        pending_discount_logs = []

        for item in items:
            conn.execute("""
                INSERT INTO order_items (order_id, product_id, product_name_snapshot,
                    quantity, unit_price, options_snapshot, tax_percent, tax_amount, line_total,
                    line_discount_type, line_discount_value, line_discount_amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (order_id, item["product_id"], item["name"], item["quantity"],
                  to_fils(item["unit_price"]), item.get("options_snapshot", ""),
                  item.get("tax_percent_snapshot", 0), to_fils(item.get("tax_amount", 0)),
                  to_fils(item["line_total"]), item.get("line_discount_type"),
                  to_fils(item.get("line_discount_value", 0)) if item.get("line_discount_type") == "fixed"
                  else item.get("line_discount_value", 0),
                  to_fils(item.get("line_discount_amount", 0))))

            if item.get("line_discount_amount", 0):
                pending_discount_logs.append(
                    f"order_id={order_id} product={item['name']} "
                    f"discount_type={item.get('line_discount_type')} "
                    f"discount_value={item.get('line_discount_value')} "
                    f"discount_amount={item.get('line_discount_amount')}"
                )

            recipe = conn.execute(
                "SELECT * FROM product_recipe WHERE product_id = ?", (item["product_id"],)
            ).fetchall()
            for r in recipe:
                used = r["quantity_used"] * item["quantity"]
                conn.execute(
                    "UPDATE inventory_items SET current_quantity = current_quantity - ?, "
                    "updated_at = ? WHERE id = ?",
                    (used, jordan_now_str(), r["inventory_item_id"])
                )
                conn.execute("""
                    INSERT INTO inventory_transactions (inventory_item_id, change_amount, reason, related_order_id, user_id)
                    VALUES (?, ?, 'بيع', ?, ?)
                """, (r["inventory_item_id"], -used, order_id, user_id))

            prod_row = conn.execute(
                "SELECT track_quantity FROM products WHERE id = ?", (item["product_id"],)
            ).fetchone()
            if prod_row and prod_row["track_quantity"]:
                conn.execute(
                    "UPDATE products SET quantity = quantity - ? WHERE id = ?",
                    (item["quantity"], item["product_id"])
                )
                conn.execute("""
                    INSERT INTO product_stock_transactions (product_id, change_amount, reason, related_order_id, user_id)
                    VALUES (?, ?, 'بيع', ?, ?)
                """, (item["product_id"], -item["quantity"], order_id, user_id))

        if payment_method == "دين":
            debts.charge_order(conn, debt_customer_id, total_amount, order_id)

        for log_msg in pending_discount_logs:
            log_action(user_id, "خصم على صنف بالسلة", log_msg, conn=conn)
        return order_id, order_number, total_amount, change_due


def get_order_with_items(order_id):
    with connect() as conn:
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            return None
        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (order_id,)
        ).fetchall()
        cashier = conn.execute(
            "SELECT full_name FROM users WHERE id = ?", (order["user_id"],)
        ).fetchone()
        actor = conn.execute("SELECT full_name FROM users WHERE id = ?",
                             (order["cancelled_by"] or order["returned_by"],)).fetchone()
        result = money.from_row(order)
        result["actor_name"] = actor["full_name"] if actor else ""
        result["reason"] = order["cancel_reason"] or order["return_reason"] or ""
        result["items"] = [money.from_row(i) for i in items]
        result["cashier_name"] = cashier["full_name"] if cashier else ""
        return result


def get_order_by_number(order_number):
    with connect() as conn:
        order = conn.execute("SELECT id FROM orders WHERE order_number = ?", (order_number.strip(),)).fetchone()
        if not order:
            return None
        return get_order_with_items(order["id"])


def return_order(order_id, user_id, reason=""):
    with transaction() as conn:
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            return False, "الفاتورة غير موجودة"
        actor = conn.execute("SELECT role FROM users WHERE id = ?", (user_id,)).fetchone()
        if actor and actor["role"] == "cashier" and not conn.execute(
                "SELECT 1 FROM shifts WHERE id = ? AND user_id = ? AND status = 'مفتوح'",
                (order["shift_id"], user_id)).fetchone():
            return False, "بتقدر ترجّع فواتير شِفتك بس. اطلب من المدير"
        if order["status"] == "مرتجعة":
            return False, "الفاتورة مسترجعة مسبقاً"
        if order["status"] == "ملغاة":
            return False, "الفاتورة ملغاة أصلاً، ما ممكن استرجاعها"

        items = conn.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
        for item in items:
            recipe = conn.execute(
                "SELECT * FROM product_recipe WHERE product_id = ?", (item["product_id"],)
            ).fetchall()
            for r in recipe:
                used = r["quantity_used"] * item["quantity"]
                conn.execute(
                    "UPDATE inventory_items SET current_quantity = current_quantity + ?, "
                    "updated_at = ? WHERE id = ?",
                    (used, jordan_now_str(), r["inventory_item_id"])
                )
                conn.execute("""
                    INSERT INTO inventory_transactions (inventory_item_id, change_amount, reason, related_order_id, user_id)
                    VALUES (?, ?, 'استرجاع فاتورة', ?, ?)
                """, (r["inventory_item_id"], used, order_id, user_id))

            prod_row = conn.execute(
                "SELECT track_quantity FROM products WHERE id = ?", (item["product_id"],)
            ).fetchone()
            if prod_row and prod_row["track_quantity"]:
                conn.execute(
                    "UPDATE products SET quantity = quantity + ? WHERE id = ?",
                    (item["quantity"], item["product_id"])
                )
                conn.execute("""
                    INSERT INTO product_stock_transactions (product_id, change_amount, reason, related_order_id, user_id)
                    VALUES (?, ?, 'استرجاع فاتورة', ?, ?)
                """, (item["product_id"], item["quantity"], order_id, user_id))

        debts.reverse_order(conn, order_id)
        open_shift_row = conn.execute(
            "SELECT id FROM shifts WHERE status = 'مفتوح' ORDER BY id = ? DESC, id DESC LIMIT 1",
            (order["shift_id"],)).fetchone()
        refund_shift_id = open_shift_row["id"] if open_shift_row else 0
        conn.execute("""
            UPDATE orders SET status = 'مرتجعة', returned_by = ?, return_reason = ?,
            returned_at = ?, refund_shift_id = ? WHERE id = ?
        """, (user_id, reason, jordan_now_str(), refund_shift_id, order_id))
        log_action(user_id, "استرجاع فاتورة", f"order_id={order_id} order_number={order['order_number']} reason={reason}", conn=conn)
        message = f"تم استرجاع الفاتورة رقم {order['order_number']} بنجاح وأُرجع المخزون المرتبط فيها"
        if order["cash_paid"] and refund_shift_id != order["shift_id"]:
            source = ("من درج الشِفت المفتوح" if refund_shift_id
                      else "من برّا الدرج لأنه ما في شِفت مفتوح")
            message += f"\nرجّع للزبون {to_dinar(order['cash_paid']):.3f} كاش، وانسجلت {source}"
        return True, message


@access.admin_only
def cancel_order(order_id, user_id, reason):
    reason = (reason or "").strip()
    if not reason:
        return False, "لازم تكتب سبب الإلغاء"
    with transaction() as conn:
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            return False, "الفاتورة غير موجودة"
        if order["status"] != "مكتملة":
            return False, f"ما بتنلغى، الفاتورة {order['status']} أصلاً"
        if conn.execute("SELECT 1 FROM shifts WHERE id = ? AND status = 'مقفول'",
                        (order["shift_id"],)).fetchone():
            return False, "الفاتورة من شِفت مقفول وما بتنلغى. استعمل المرتجع"

        for mv in conn.execute("SELECT * FROM inventory_transactions "
                               "WHERE related_order_id = ? AND reason = 'بيع'", (order_id,)).fetchall():
            conn.execute("UPDATE inventory_items SET current_quantity = current_quantity - ?, "
                         "updated_at = ? WHERE id = ?",
                         (mv["change_amount"], jordan_now_str(), mv["inventory_item_id"]))
            conn.execute("INSERT INTO inventory_transactions "
                         "(inventory_item_id, change_amount, reason, related_order_id, user_id) "
                         "VALUES (?, ?, 'إلغاء فاتورة', ?, ?)",
                         (mv["inventory_item_id"], -mv["change_amount"], order_id, user_id))
        for mv in conn.execute("SELECT * FROM product_stock_transactions "
                               "WHERE related_order_id = ? AND reason = 'بيع'", (order_id,)).fetchall():
            conn.execute("UPDATE products SET quantity = quantity - ? WHERE id = ?",
                         (mv["change_amount"], mv["product_id"]))
            conn.execute("INSERT INTO product_stock_transactions "
                         "(product_id, change_amount, reason, related_order_id, user_id) "
                         "VALUES (?, ?, 'إلغاء فاتورة', ?, ?)",
                         (mv["product_id"], -mv["change_amount"], order_id, user_id))

        debts.reverse_order(conn, order_id, "إلغاء فاتورة")
        conn.execute("UPDATE orders SET status = 'ملغاة', cancelled_by = ?, cancel_reason = ?, "
                     "cancelled_at = ? WHERE id = ?",
                     (user_id, reason, jordan_now_str(), order_id))
        log_action(user_id, "إلغاء فاتورة",
               f"order_id={order_id} order_number={order['order_number']} reason={reason}", conn=conn)
        return True, f"تم إلغاء الفاتورة رقم {order['order_number']} وإرجاع المخزون"


def get_recent_orders(limit=30, shift_id=None):
    with connect() as conn:
        params = []
        shift_filter = ""
        if shift_id:
            shift_filter = " AND o.shift_id = ?"
            params.append(shift_id)
        params.append(limit)
        rows = conn.execute(f"""
            SELECT o.id, o.order_number, o.created_at, o.total_amount, o.status, u.full_name as cashier_name
            FROM orders o
            JOIN users u ON o.user_id = u.id
            WHERE o.status != 'ملغاة'{shift_filter}
            ORDER BY o.created_at DESC
            LIMIT ?
        """, params).fetchall()
        return [money.from_row(r) for r in rows]


def get_orders_by_customer(customer_id):
    with connect() as conn:
        rows = conn.execute("""
            SELECT o.*, u.full_name as cashier_name
            FROM orders o JOIN users u ON o.user_id = u.id
            WHERE o.customer_id = ?
            ORDER BY o.created_at DESC
        """, (customer_id,)).fetchall()
        return [money.from_row(r) for r in rows]


def get_orders_for_shift(shift_id, user_id=None):
    with connect() as conn:
        if user_id:
            rows = conn.execute("""
                SELECT o.*, c.name as customer_name, c.phone as customer_phone
                FROM orders o LEFT JOIN customers c ON o.customer_id = c.id
                WHERE o.shift_id = ? AND o.user_id = ?
                ORDER BY o.created_at DESC
            """, (shift_id, user_id)).fetchall()
        else:
            rows = conn.execute("""
                SELECT o.*, c.name as customer_name, c.phone as customer_phone
                FROM orders o LEFT JOIN customers c ON o.customer_id = c.id
                WHERE o.shift_id = ?
                ORDER BY o.created_at DESC
            """, (shift_id,)).fetchall()
        return [money.from_row(r) for r in rows]


def get_all_orders(date_from=None, date_to=None, status_filter=None):
    with connect() as conn:
        conditions = []
        params = []
        if date_from:
            conditions.append("date(o.created_at) >= ?")
            params.append(date_from)
        if date_to:
            conditions.append("date(o.created_at) <= ?")
            params.append(date_to)
        if status_filter and status_filter != "الكل":
            conditions.append("o.status = ?")
            params.append(status_filter)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        rows = conn.execute(f"""
            SELECT o.id, o.order_number, o.created_at, o.total_amount, o.status,
                   o.payment_method, o.discount_amount, o.tax_amount,
                   u.full_name as cashier_name,
                   c.name as customer_name,
                   actor.full_name as actor_name,
                   COALESCE(o.cancel_reason, o.return_reason, '') as reason
            FROM orders o
            JOIN users u ON o.user_id = u.id
            LEFT JOIN users actor ON actor.id = COALESCE(o.cancelled_by, o.returned_by)
            LEFT JOIN customers c ON o.customer_id = c.id
            {where}
            ORDER BY o.created_at DESC
        """, params).fetchall()
        return [money.from_row(r) for r in rows]
