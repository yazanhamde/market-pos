from database.money import to_fils
from utils.time_utils import jordan_now, jordan_now_str

DAYS = ((5, "السبت"), (6, "الأحد"), (0, "الإثنين"), (1, "الثلاثاء"),
        (2, "الأربعاء"), (3, "الخميس"), (4, "الجمعة"))


def ensure_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS supplier_visits (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'مورد',
        phone TEXT DEFAULT '', days TEXT DEFAULT '', note TEXT DEFAULT '',
        last_visit TEXT DEFAULT '')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS supplier_entries (
        id INTEGER PRIMARY KEY, supplier_id INTEGER, cents INTEGER NOT NULL,
        note TEXT DEFAULT '', created_at TEXT NOT NULL, cash_shift_id INTEGER)""")


def _connect():
    from database.db_setup import get_connection
    conn = get_connection()
    ensure_schema(conn)
    conn.commit()
    return conn


def _run(sql, params=()):
    conn = _connect()
    try:
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        conn.commit()
        return rows
    finally:
        conn.close()


def all_suppliers():
    return _run("SELECT * FROM supplier_visits ORDER BY name")


def save(supplier_id, name, kind, phone, days, note):
    values = (name, kind, phone, ",".join(map(str, days)), note)
    if supplier_id:
        _run("UPDATE supplier_visits SET name=?, kind=?, phone=?, days=?, note=? WHERE id=?",
             values + (supplier_id,))
    else:
        _run("INSERT INTO supplier_visits (name, kind, phone, days, note) VALUES (?,?,?,?,?)", values)


def delete(supplier_id):
    if balances().get(supplier_id, 0):
        raise ValueError("ما بينحذف وإله ذمة عليك. سدّدها أول.")
    conn = _connect()
    try:
        with conn:
            conn.execute("UPDATE supplier_entries SET supplier_id=NULL WHERE supplier_id=?", (supplier_id,))
            conn.execute("DELETE FROM supplier_visits WHERE id=?", (supplier_id,))
    finally:
        conn.close()


def balances():
    return {r["supplier_id"]: r["fils"] for r in _run(
        "SELECT supplier_id, SUM(fils) AS fils FROM supplier_entries "
        "WHERE supplier_id IS NOT NULL GROUP BY supplier_id")}


def entries(supplier_id):
    return _run("SELECT * FROM supplier_entries WHERE supplier_id=? ORDER BY id DESC", (supplier_id,))


def _insert(conn, supplier_id, cents, note, shift_id=None):
    conn.execute("INSERT INTO supplier_entries (supplier_id, fils, note, created_at, cash_shift_id) "
                 "VALUES (?,?,?,?,?)",
                 (supplier_id, cents, note, jordan_now_str("%Y-%m-%d %H:%M"), shift_id))


def _check_shift(conn, shift_id):
    if shift_id and not conn.execute("SELECT 1 FROM shifts WHERE id=? AND status='مفتوح'",
                                     (shift_id,)).fetchone():
        raise ValueError("الشِفت تسكّر، ما بينفع الدفع من درجه.")


def add_invoice(supplier_id, total, paid=0, note="", shift_id=None):
    total, paid = to_fils(total), to_fils(paid)
    if total <= 0 or not 0 <= paid <= total:
        raise ValueError("المبلغ مش صحيح.")
    conn = _connect()
    try:
        with conn:
            _check_shift(conn, shift_id if paid else None)
            _insert(conn, supplier_id, total, note)
            if paid:
                _insert(conn, supplier_id, -paid, note, shift_id)
    finally:
        conn.close()


def pay(supplier_id, amount, note="", shift_id=None):
    cents = to_fils(amount)
    if not 0 < cents <= balances().get(supplier_id, 0):
        raise ValueError("المبلغ لازم يكون أكبر من صفر وما يزيد عن الذمة.")
    conn = _connect()
    try:
        with conn:
            _check_shift(conn, shift_id)
            _insert(conn, supplier_id, -cents, note, shift_id)
    finally:
        conn.close()


def delete_last_entry(supplier_id):
    rows = entries(supplier_id)
    if not rows:
        return
    shift_id = rows[0]["cash_shift_id"]
    if shift_id and not _run("SELECT 1 FROM shifts WHERE id=? AND status='مفتوح'", (shift_id,)):
        raise ValueError("هاي دفعة من درج شِفت مقفول، ما بتنحذف.")
    _run("DELETE FROM supplier_entries WHERE id=?", (rows[0]["id"],))


def cash_paid(conn, shift_id):
    ensure_schema(conn)
    return conn.execute("SELECT COALESCE(SUM(-fils), 0) FROM supplier_entries WHERE cash_shift_id=?",
                        (shift_id,)).fetchone()[0] / 1000


def mark_arrived(supplier_id):
    _run("UPDATE supplier_visits SET last_visit=? WHERE id=?",
         (jordan_now().date().isoformat(), supplier_id))


def day_names(days):
    chosen = days.split(",")
    return "، ".join(name for number, name in DAYS if str(number) in chosen)


def due_today():
    today = jordan_now().date()
    return [s for s in all_suppliers()
            if str(today.weekday()) in s["days"].split(",") and s["last_visit"] != today.isoformat()]


from database.access import admin_only
save, delete = admin_only(save), admin_only(delete)
add_invoice, pay, delete_last_entry = map(admin_only, (add_invoice, pay, delete_last_entry))
