from database import access
from database.db_setup import connect, log_action

SALES = ("order_items", "orders", "shifts", "expenses", "debt_entries",
         "debt_customers", "supplier_entries", "customers", "audit_log")
PRODUCTS = ("product_recipe", "product_barcodes", "option_values", "option_groups",
            "purchases", "inventory_transactions", "product_stock_transactions",
            "inventory_items", "products", "categories")
SCOPES = {"reports": SALES, "products": PRODUCTS, "all": SALES + PRODUCTS}


@access.admin_only
def wipe(scope, admin_id):
    tables = SCOPES[scope]
    with connect() as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM shifts WHERE status = 'مفتوح'").fetchone():
                raise ValueError("في شِفت مفتوح. اقفله أول.")
            for table in tables:
                conn.execute(f"DELETE FROM {table}")
                conn.execute("DELETE FROM sqlite_sequence WHERE name = ?", (table,))
            if scope == "products":
                conn.execute("UPDATE order_items SET product_id = NULL")
            conn.execute("DELETE FROM settings WHERE key = 'held_invoices'")
            if scope != "products":
                conn.execute("UPDATE supplier_visits SET last_visit = ''")
            log_action(admin_id, "مسح بيانات", scope, conn)
