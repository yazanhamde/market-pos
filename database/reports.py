from database import debts
from database import suppliers
from database import refunds
from database import money
from database.money import to_dinar
from database.db_setup import connect


def get_inventory_report():
    with connect() as conn:
        rows = conn.execute("""
            SELECT p.*, c.name as category_name
            FROM products p
            JOIN categories c ON p.category_id = c.id
            WHERE p.track_quantity = 1
            ORDER BY p.quantity ASC, p.name
        """).fetchall()
        result = []
        for r in rows:
            d = money.from_row(r)
            if d["quantity"] <= 0:
                d["stock_status"] = "نافذ"
                d["stock_color"] = "red"
            elif d["quantity"] <= 3:
                d["stock_status"] = "قرب النفاذ"
                d["stock_color"] = "yellow"
            else:
                d["stock_status"] = "متوفر"
                d["stock_color"] = "green"
            result.append(d)
        return result


def get_inventory_sales_report(date_from: str, date_to: str):
    with connect() as conn:
        rows = conn.execute("""
            SELECT
                c.id   AS category_id,
                COALESCE(c.name, 'أصناف محذوفة') AS category_name,
                oi.product_name_snapshot,
                SUM(oi.quantity)   AS total_qty,
                SUM(oi.line_total) AS total_amount
            FROM order_items oi
            JOIN orders o   ON oi.order_id   = o.id
            LEFT JOIN products p ON oi.product_id = p.id
            LEFT JOIN categories c ON p.category_id = c.id
            WHERE o.created_at BETWEEN ? AND ?
              AND o.status = 'مكتملة'
            GROUP BY c.id, c.name, oi.product_name_snapshot
            ORDER BY category_name, total_amount DESC
        """, (date_from + " 00:00:00", date_to + " 23:59:59")).fetchall()

        categories = {}
        for r in map(money.from_row, rows):
            cat = r["category_name"]
            if cat not in categories:
                categories[cat] = {"category_id": r["category_id"],
                                    "category_name": cat,
                                    "total_qty": 0,
                                    "total_amount": 0.0,
                                    "items": []}
            categories[cat]["total_qty"]    += r["total_qty"]
            categories[cat]["total_amount"] += r["total_amount"]
            categories[cat]["items"].append({
                "product_name": r["product_name_snapshot"],
                "total_qty":    r["total_qty"],
                "total_amount": round(r["total_amount"], 3),
            })

        sorted_cats = sorted(categories.values(), key=lambda x: x["total_amount"], reverse=True)
        for cat in sorted_cats:
            cat["total_amount"] = round(cat["total_amount"], 3)

        grand_total_qty    = sum(c["total_qty"]    for c in sorted_cats)
        grand_total_amount = round(sum(c["total_amount"] for c in sorted_cats), 3)

        return {
            "date_from": date_from,
            "date_to":   date_to,
            "categories": sorted_cats,
            "grand_total_qty":    grand_total_qty,
            "grand_total_amount": grand_total_amount,
        }


def get_shifts_report(date_from, date_to, user_id=None):
    with connect() as conn:
        params = [date_from + " 00:00:00", date_to + " 23:59:59"]
        user_filter = ""
        if user_id:
            user_filter = " AND s.user_id = ?"
            params.append(user_id)
        rows = conn.execute(f"""
            SELECT s.*, CASE WHEN s.cashier_name != '' THEN s.cashier_name ELSE u.full_name END as cashier_name,
                (SELECT COALESCE(SUM(o.total_amount), 0) FROM orders o
                    WHERE o.shift_id = s.id AND {refunds.counted('o')}) as total_sales,
                (SELECT COALESCE(SUM(o.cash_paid), 0) FROM orders o
                    WHERE o.shift_id = s.id AND {refunds.counted('o')}) as cash_total,
                (SELECT COALESCE(SUM(o.card_paid), 0) FROM orders o
                    WHERE o.shift_id = s.id AND {refunds.counted('o')}) as network_total,
                (SELECT COUNT(*) FROM orders o
                    WHERE o.shift_id = s.id AND {refunds.counted('o')}) as orders_count
            FROM shifts s
            JOIN users u ON s.user_id = u.id
            WHERE s.started_at BETWEEN ? AND ?{user_filter}
            ORDER BY s.started_at DESC
        """, params).fetchall()
        result = [{**money.from_row(r), "debt_cash": debts.cash_collected(conn, r["id"]),
                   "supplier_cash": suppliers.cash_paid(conn, r["id"]),
                   "refund_cash": refunds.cash_refunded(conn, r["id"])} for r in rows]
        return result


def get_shift_detail(shift_id):
    with connect() as conn:

        shift = conn.execute("""
            SELECT s.*, CASE WHEN s.cashier_name != '' THEN s.cashier_name ELSE u.full_name END as cashier_name
            FROM shifts s
            JOIN users u ON s.user_id = u.id
            WHERE s.id = ?
        """, (shift_id,)).fetchone()

        if not shift:
            return None

        summary = conn.execute(f"""
            SELECT
                COUNT(*) as orders_count,
                COALESCE(SUM(total_amount), 0) as total_sales,
                COALESCE(SUM(cash_paid), 0) as cash_total,
                COALESCE(SUM(card_paid), 0) as network_total,
                COALESCE(SUM(discount_amount), 0) + (SELECT COALESCE(SUM(oi.line_discount_amount), 0)
                    FROM order_items oi JOIN orders d ON d.id = oi.order_id
                    WHERE d.shift_id = :shift_id AND {refunds.counted('d')}) as total_discount,
                COALESCE(SUM(tax_amount), 0) as total_tax
            FROM orders
            WHERE shift_id = :shift_id AND {refunds.counted()}
        """, {"shift_id": shift_id}).fetchone()

        orders = conn.execute("""
            SELECT o.id, o.order_number, o.created_at, o.total_amount,
                   o.payment_method, o.cash_paid, o.card_paid, o.discount_amount,
                   o.tax_amount, o.status,
                   COALESCE(c.name, o.order_number) as customer_label
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            WHERE o.shift_id = ?
            ORDER BY o.created_at ASC
        """, (shift_id,)).fetchall()

        debt_cash = debts.cash_collected(conn, shift_id)
        supplier_cash = suppliers.cash_paid(conn, shift_id)
        refund_cash = refunds.cash_refunded(conn, shift_id)
        return {
            "refund_cash": refund_cash,
            "shift": money.from_row(shift),
            "debt_cash": debt_cash,
            "supplier_cash": supplier_cash,
            "summary": money.from_row(summary),
            "orders": [money.from_row(r) for r in orders],
        }


def get_returned_orders_report(date_from, date_to, user_id=None):
    with connect() as conn:
        params = [date_from + " 00:00:00", date_to + " 23:59:59"]
        user_filter = ""
        if user_id:
            user_filter = " AND o.returned_by = ?"
            params.append(user_id)
        rows = conn.execute(f"""
            SELECT o.id, o.order_number, o.created_at, o.total_amount, o.payment_method,
                   o.order_type, o.return_reason, o.returned_at,
                   cashier.full_name as cashier_name,
                   returner.full_name as returned_by_name
            FROM orders o
            JOIN users cashier ON o.user_id = cashier.id
            LEFT JOIN users returner ON o.returned_by = returner.id
            WHERE o.status = 'مرتجعة' AND o.returned_at BETWEEN ? AND ?{user_filter}
            ORDER BY o.returned_at DESC
        """, params).fetchall()
        return [money.from_row(r) for r in rows]


def get_profit_loss_report(date_from, date_to, include_expenses=True):
    with connect() as conn:
        rows = conn.execute("""
            SELECT oi.product_name_snapshot, oi.quantity, oi.line_total, oi.line_discount_amount,
                   COALESCE(oi.unit_cost, p.cost_price, 0) as cost_price
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            LEFT JOIN products p ON oi.product_id = p.id
            WHERE o.created_at BETWEEN ? AND ? AND o.status = 'مكتملة'
        """, (date_from + " 00:00:00", date_to + " 23:59:59")).fetchall()

        revenue = 0.0
        cost = 0.0
        by_product = {}
        for r in map(money.from_row, rows):
            line_revenue = r["line_total"]
            line_cost = r["cost_price"] * r["quantity"]
            revenue += line_revenue
            cost += line_cost
            key = r["product_name_snapshot"]
            if key not in by_product:
                by_product[key] = {"product_name": key, "quantity": 0, "revenue": 0.0, "cost": 0.0}
            by_product[key]["quantity"] += r["quantity"]
            by_product[key]["revenue"] += line_revenue
            by_product[key]["cost"] += line_cost

        expenses_total = 0.0
        if include_expenses:
            expenses_total = conn.execute("""
                SELECT COALESCE(SUM(amount), 0) as total FROM expenses
                WHERE created_at BETWEEN ? AND ?
            """, (date_from + " 00:00:00", date_to + " 23:59:59")).fetchone()["total"]

        if include_expenses:
            expenses_total = to_dinar(expenses_total)

        gross_profit = revenue - cost
        net_profit = gross_profit - expenses_total

        for p in by_product.values():
            p["profit"] = p["revenue"] - p["cost"]

        return {
            "date_from": date_from, "date_to": date_to,
            "revenue": round(revenue, 3), "cost": round(cost, 3),
            "gross_profit": round(gross_profit, 3),
            "expenses_total": round(expenses_total, 3),
            "net_profit": round(net_profit, 3),
            "by_product": sorted(by_product.values(), key=lambda x: x["profit"], reverse=True),
        }


def get_daily_report(date_str, user_id=None):
    with connect() as conn:
        params = [date_str]
        user_filter = ""
        if user_id:
            user_filter = " AND o.user_id = ?"
            params.append(user_id)

        orders = conn.execute(f"""
            SELECT o.*, u.full_name as cashier_name, c.name as customer_name, c.phone as customer_phone
            FROM orders o
            JOIN users u ON o.user_id = u.id
            LEFT JOIN customers c ON o.customer_id = c.id
            WHERE date(o.created_at) = ? AND o.status = 'مكتملة'{user_filter}
            ORDER BY o.created_at DESC
        """, params).fetchall()

        top_products = conn.execute(f"""
            SELECT product_name_snapshot, SUM(quantity) as total_qty, SUM(line_total) as total_amount
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE date(o.created_at) = ? AND o.status = 'مكتملة'{user_filter}
            GROUP BY product_name_snapshot
            ORDER BY total_qty DESC
            LIMIT 10
        """, params).fetchall()

        line_discounts = conn.execute(f"""
            SELECT COALESCE(SUM(oi.line_discount_amount), 0) FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE date(o.created_at) = ? AND o.status = 'مكتملة'{user_filter}
        """, params).fetchone()[0]

        orders = [money.from_row(o) for o in orders]
        top_products = [money.from_row(p) for p in top_products]
        line_discounts = to_dinar(line_discounts)
        return {
            "date": date_str,
            "orders_count": len(orders),
            "total_sales": sum(o["total_amount"] for o in orders),
            "total_tax": sum(o["tax_amount"] for o in orders),
            "total_discount": sum(o["discount_amount"] for o in orders) + line_discounts,
            "top_products": top_products,
            "orders": orders,
        }


def get_monthly_report(year, month, day_from=None, day_to=None, user_id=None):
    with connect() as conn:
        import calendar
        last_day = calendar.monthrange(year, month)[1]
        day_start = day_from if day_from else 1
        day_end = day_to if day_to else last_day
        day_start = max(1, min(day_start, last_day))
        day_end = max(1, min(day_end, last_day))
        if day_start > day_end:
            day_start, day_end = day_end, day_start
        month_str = f"{year:04d}-{month:02d}"
        date_start = f"{year:04d}-{month:02d}-{day_start:02d} 00:00:00"
        date_end   = f"{year:04d}-{month:02d}-{day_end:02d} 23:59:59"

        orders = conn.execute(f"""
            SELECT o.*, u.full_name as cashier_name, c.name as customer_name, c.phone as customer_phone
            FROM orders o
            JOIN users u ON o.user_id = u.id
            LEFT JOIN customers c ON o.customer_id = c.id
            WHERE o.created_at BETWEEN ? AND ? AND o.status = 'مكتملة'
                  AND (? IS NULL OR o.user_id = ?)
            ORDER BY o.created_at DESC
        """, (date_start, date_end, user_id, user_id)).fetchall()

        top_products = conn.execute("""
            SELECT product_name_snapshot, SUM(quantity) as total_qty, SUM(line_total) as total_amount
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE o.created_at BETWEEN ? AND ? AND o.status = 'مكتملة'
                  AND (? IS NULL OR o.user_id = ?)
            GROUP BY product_name_snapshot
            ORDER BY total_qty DESC
            LIMIT 10
        """, (date_start, date_end, user_id, user_id)).fetchall()

        orders = [money.from_row(o) for o in orders]
        top_products = [money.from_row(p) for p in top_products]
        return {
            "month": month_str,
            "day_from": day_start, "day_to": day_end,
            "orders_count": len(orders),
            "total_sales": sum(o["total_amount"] for o in orders),
            "top_products": top_products,
            "orders": orders,
        }
