from database import money
from database.money import to_fils
from database.db_setup import connect, transaction, log_action
from database import access


def get_tracked_quantity(product_id):
    with connect() as conn:
        row = conn.execute("SELECT quantity FROM products WHERE id = ? AND track_quantity = 1",
                           (product_id,)).fetchone()
        return row["quantity"] if row else None


def get_categories(active_only=True):
    with connect() as conn:
        q = "SELECT * FROM categories"
        if active_only:
            q += " WHERE is_active = 1"
        q += " ORDER BY display_order, id"
        rows = conn.execute(q).fetchall()
        return [money.from_row(r) for r in rows]


@access.admin_only
def add_category(name, display_order=0):
    with transaction() as conn:
        conn.execute("INSERT INTO categories (name, display_order) VALUES (?, ?)", (name, display_order))


@access.admin_only
def update_category(category_id, name):
    with transaction() as conn:
        conn.execute("UPDATE categories SET name = ? WHERE id = ?", (name, category_id))


def set_category_active(category_id, is_active):
    with transaction() as conn:
        conn.execute("UPDATE categories SET is_active = ? WHERE id = ?", (is_active, category_id))


def get_products_by_category(category_id, active_only=True):
    with connect() as conn:
        q = "SELECT * FROM products WHERE category_id = ?"
        if active_only:
            q += " AND is_active = 1"
        q += " ORDER BY display_order, id"
        rows = conn.execute(q, (category_id,)).fetchall()
        return [money.from_row(r) for r in rows]


@access.admin_only
def add_product(category_id, name, base_price, cost_price=0, barcode=None, tax_percent=0,
                 track_quantity=0, quantity=0):
    with transaction() as conn:
        conn.execute(
            """INSERT INTO products (category_id, name, base_price, cost_price, barcode, tax_percent,
               track_quantity, quantity) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (category_id, name, to_fils(base_price), to_fils(cost_price), barcode, tax_percent,
             1 if track_quantity else 0, quantity)
        )


@access.admin_only
def update_product_price(product_id, new_price, user_id):
    with transaction() as conn:
        conn.execute("UPDATE products SET base_price = ? WHERE id = ?", (to_fils(new_price), product_id))
        log_action(user_id, "تعديل سعر منتج", f"product_id={product_id} new_price={new_price}", conn=conn)


@access.admin_only
def update_product(product_id, name, base_price, cost_price, category_id, barcode=None, user_id=None,
                    tax_percent=None, track_quantity=None, quantity=None):
    with transaction() as conn:
        base_fils, cost_fils = to_fils(base_price), to_fils(cost_price)
        if tax_percent is None:
            conn.execute(
                "UPDATE products SET name = ?, base_price = ?, cost_price = ?, category_id = ?, barcode = ? WHERE id = ?",
                (name, base_fils, cost_fils, category_id, barcode, product_id)
            )
        else:
            conn.execute(
                "UPDATE products SET name = ?, base_price = ?, cost_price = ?, category_id = ?, barcode = ?, tax_percent = ? WHERE id = ?",
                (name, base_fils, cost_fils, category_id, barcode, tax_percent, product_id)
            )
        if track_quantity is not None:
            conn.execute("UPDATE products SET track_quantity = ? WHERE id = ?",
                          (1 if track_quantity else 0, product_id))
        if quantity is not None:
            conn.execute("UPDATE products SET quantity = ? WHERE id = ?", (quantity, product_id))
        if user_id:
            log_action(user_id, "تعديل منتج", f"product_id={product_id} name={name}", conn=conn)


def set_product_quantity(product_id, new_quantity, user_id, reason="تعديل يدوي للكمية"):
    with transaction() as conn:
        row = conn.execute("SELECT quantity FROM products WHERE id = ?", (product_id,)).fetchone()
        old_qty = row["quantity"] if row else 0
        change = new_quantity - old_qty
        conn.execute("UPDATE products SET quantity = ? WHERE id = ?", (new_quantity, product_id))
        conn.execute("""
            INSERT INTO product_stock_transactions (product_id, change_amount, reason, user_id)
            VALUES (?, ?, ?, ?)
        """, (product_id, change, reason, user_id))
        log_action(user_id, "تعديل كمية منتج", f"product_id={product_id} من {old_qty} إلى {new_quantity}", conn=conn)


def get_product_stock_status(product):
    if not product.get("track_quantity"):
        return None
    qty = product.get("quantity", 0) or 0
    if qty <= 0:
        return "red"
    elif qty <= 3:
        return "yellow"
    return "green"


def search_products_by_name(query, active_only=True):
    with connect() as conn:
        like = f"%{query.strip()}%"
        q = "SELECT p.*, c.name as category_name FROM products p JOIN categories c ON p.category_id = c.id WHERE p.name LIKE ?"
        params = [like]
        if active_only:
            q += " AND p.is_active = 1"
        q += " ORDER BY p.name LIMIT 30"
        rows = conn.execute(q, params).fetchall()
        return [money.from_row(r) for r in rows]


def set_product_active(product_id, is_active, user_id=None):
    with transaction() as conn:
        conn.execute("UPDATE products SET is_active = ? WHERE id = ?", (is_active, product_id))
        if user_id:
            log_action(user_id, "تفعيل/تعطيل منتج", f"product_id={product_id} is_active={is_active}", conn=conn)


class ProductInStockError(Exception):
    def __init__(self, quantity):
        self.quantity = quantity
        super().__init__(f"المنتج لسا فيه رصيد مخزون ({quantity}) - لازم يصير نافذ أولاً قبل الحذف")


@access.admin_only
def delete_product(product_id, user_id=None):
    with transaction() as conn:
        row = conn.execute(
            "SELECT track_quantity, quantity FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        if row and row["track_quantity"] and row["quantity"] > 0:
            raise ProductInStockError(row["quantity"])

        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        if user_id:
            log_action(user_id, "حذف منتج", f"product_id={product_id}", conn=conn)


def get_product_by_barcode(barcode):
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM products WHERE barcode = ? AND is_active = 1", (barcode,)
        ).fetchall()
        found_ids = {r["id"] for r in rows}

        extra = conn.execute("""
            SELECT p.* FROM products p
            JOIN product_barcodes pb ON pb.product_id = p.id
            WHERE pb.barcode = ? AND p.is_active = 1
        """, (barcode,)).fetchall()

        result = list(rows)
        for r in extra:
            if r["id"] not in found_ids:
                result.append(r)
                found_ids.add(r["id"])
        return [money.from_row(r) for r in result]


def get_product_barcodes(product_id):
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM product_barcodes WHERE product_id = ? ORDER BY created_at",
            (product_id,)
        ).fetchall()
        return [money.from_row(r) for r in rows]


@access.admin_only
def add_product_barcode(product_id, barcode, note=None):
    barcode = barcode.strip()
    if not barcode:
        return "الباركود فاضي"
    try:
        with transaction() as conn:
            existing_main = conn.execute(
                "SELECT id, name FROM products WHERE barcode = ?", (barcode,)
            ).fetchone()
            if existing_main:
                return f"هاد الباركود مسجّل أصلاً كباركود رئيسي للمنتج: {existing_main['name']}"

            existing_extra = conn.execute(
                "SELECT p.name FROM products p JOIN product_barcodes pb ON pb.product_id = p.id "
                "WHERE pb.barcode = ?", (barcode,)).fetchone()
            if existing_extra:
                return f"هاد الباركود مضاف مسبقاً كباركود إضافي للمنتج: {existing_extra['name']}"

            conn.execute(
                "INSERT INTO product_barcodes (product_id, barcode, note) VALUES (?, ?, ?)",
                (product_id, barcode, note)
            )
        return True
    except Exception as e:
        return str(e)


@access.admin_only
def delete_product_barcode(barcode_id):
    with transaction() as conn:
        conn.execute("DELETE FROM product_barcodes WHERE id = ?", (barcode_id,))


def get_all_products_flat():
    with connect() as conn:
        rows = conn.execute("""
            SELECT p.*, c.name as category_name
            FROM products p
            JOIN categories c ON p.category_id = c.id
            ORDER BY c.display_order, p.display_order, p.id
        """).fetchall()
        return [money.from_row(r) for r in rows]


@access.admin_only
def add_option_group(product_id, name, is_required=0, allow_multiple=0):
    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO option_groups (product_id, name, is_required, allow_multiple) VALUES (?, ?, ?, ?)",
            (product_id, name, is_required, allow_multiple)
        )
        group_id = cur.lastrowid
        return group_id


@access.admin_only
def delete_option_group(group_id):
    with transaction() as conn:
        conn.execute("DELETE FROM option_groups WHERE id = ?", (group_id,))


@access.admin_only
def add_option_value(option_group_id, name, extra_price=0):
    with transaction() as conn:
        conn.execute(
            "INSERT INTO option_values (option_group_id, name, extra_price) VALUES (?, ?, ?)",
            (option_group_id, name, to_fils(extra_price))
        )


@access.admin_only
def delete_option_value(value_id):
    with transaction() as conn:
        conn.execute("DELETE FROM option_values WHERE id = ?", (value_id,))


def get_product_options(product_id):
    with connect() as conn:
        groups = conn.execute(
            "SELECT * FROM option_groups WHERE product_id = ?", (product_id,)
        ).fetchall()
        result = []
        for g in groups:
            values = conn.execute(
                "SELECT * FROM option_values WHERE option_group_id = ?", (g["id"],)
            ).fetchall()
            result.append({**money.from_row(g), "values": [money.from_row(v) for v in values]})
        return result


def get_low_stock_items():
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM inventory_items WHERE current_quantity <= min_quantity_alert"
        ).fetchall()
        return [money.from_row(r) for r in rows]


def get_quick_sale_product():
    with transaction() as conn:
        cat = conn.execute("SELECT * FROM categories WHERE name = '__quick_sale__'").fetchone()
        if not cat:
            cur = conn.execute(
                "INSERT INTO categories (name, display_order, is_active) VALUES ('__quick_sale__', 999, 0)"
            )
            cat_id = cur.lastrowid
        else:
            cat_id = cat["id"]

        prod = conn.execute("SELECT * FROM products WHERE category_id = ? AND name = '__quick_sale__'",
                             (cat_id,)).fetchone()
        if not prod:
            cur = conn.execute(
                "INSERT INTO products (category_id, name, base_price, is_active) VALUES (?, '__quick_sale__', 0, 0)",
                (cat_id,)
            )
            prod_id = cur.lastrowid
        else:
            prod_id = prod["id"]
        return prod_id
