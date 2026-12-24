from database import throttle
from database import money
from database.db_setup import connect, transaction, hash_password, check_password, PBKDF2_PREFIX, log_action
from database import access


def _fail(conn, scope, user_id, details):
    locked = throttle.record_failure(conn, scope)
    conn.execute("INSERT INTO audit_log (user_id, action_type, details) VALUES (?, ?, ?)",
                 (user_id, "محاولة دخول فاشلة", details + (" (انقفل مؤقتاً)" if locked else "")))
    conn.commit()
    if locked:
        raise throttle.TooManyAttempts(throttle.LOCK_SECONDS)


def verify_login(username, password):
    scope = f"login:{username}"
    with transaction() as conn:
        throttle.check(conn, scope)
        row = conn.execute(
            "SELECT * FROM users WHERE username = ? AND is_active = 1",
            (username,)
        ).fetchone()
        if not row or not check_password(password, row["password_salt"], row["password_hash"]):
            _fail(conn, scope, row["id"] if row else None,
                  f"شاشة الدخول: {username}" if row else "شاشة الدخول: اسم دخول غير موجود")
            return None
        throttle.reset(conn, scope)
        user = money.from_row(row)
        if not row["password_hash"].startswith(PBKDF2_PREFIX):
            h, salt = hash_password(password)
            conn.execute("UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
                         (h, salt, row["id"]))
            user.update(password_hash=h, password_salt=salt)
        return user


def verify_admin_password(password, requested_by=None, purpose=""):
    scope = "admin_approval"
    with transaction() as conn:
        throttle.check(conn, scope)
        rows = conn.execute("SELECT * FROM users "
                            "WHERE role = 'admin' AND is_active = 1 AND must_change_password = 0").fetchall()
        for r in rows:
            if check_password(password, r["password_salt"], r["password_hash"]):
                throttle.reset(conn, scope)
                return money.from_row(r)
        _fail(conn, scope, requested_by, f"موافقة المدير: {purpose}")
        return None


def get_all_users():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        return [money.from_row(r) for r in rows]


def get_user_by_id(user_id):
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return money.from_row(row) if row else None


def username_exists(username, exclude_user_id=None):
    with connect() as conn:
        if exclude_user_id:
            row = conn.execute(
                "SELECT id FROM users WHERE username = ? AND id != ?", (username, exclude_user_id)
            ).fetchone()
        else:
            row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        return row is not None


@access.admin_only
def add_user(full_name, username, password, role, created_by=None):
    h, salt = hash_password(password)
    with transaction() as conn:
        conn.execute(
            """INSERT INTO users (full_name, username, password_hash, password_salt, role, must_change_password)
               VALUES (?, ?, ?, ?, ?, 1)""",
            (full_name, username, h, salt, role)
        )
        if created_by:
            log_action(created_by, "إضافة مستخدم جديد", f"username={username} role={role}", conn=conn)


@access.admin_only
def update_user(user_id, full_name, role, updated_by=None):
    with transaction() as conn:
        conn.execute("UPDATE users SET full_name = ?, role = ? WHERE id = ?", (full_name, role, user_id))
        if updated_by:
            log_action(updated_by, "تعديل بيانات مستخدم", f"user_id={user_id} full_name={full_name} role={role}", conn=conn)


@access.admin_only
def set_user_active(user_id, is_active, changed_by=None):
    with transaction() as conn:
        conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (is_active, user_id))
        if changed_by:
            log_action(changed_by, "تفعيل/تعطيل مستخدم", f"user_id={user_id} is_active={is_active}", conn=conn)


@access.admin_only
def delete_user(user_id, deleted_by):
    with transaction() as conn:
        conn.execute("UPDATE users SET is_active = 0, username = username || '#محذوف' || id WHERE id = ?",
                     (user_id,))
        log_action(deleted_by, "حذف مستخدم", f"user_id={user_id}", conn=conn)


def change_password(user_id, new_password, force_change_again=False, changed_by=None):
    h, salt = hash_password(new_password)
    with transaction() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, password_salt = ?, must_change_password = ? WHERE id = ?",
            (h, salt, 1 if force_change_again else 0, user_id)
        )
        log_action(changed_by or user_id, "تغيير كلمة السر", f"user_id={user_id}", conn=conn)


@access.admin_only
def admin_reset_password(user_id, new_password, admin_id):
    change_password(user_id, new_password, force_change_again=True, changed_by=admin_id)
