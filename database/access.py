from functools import wraps

role = None
CASHIER_SETTINGS = {"dark_mode", "supplier_popup_date", "held_invoices", "last_backup", "backup_error"}


def admin_only(fn):
    @wraps(fn)
    def guarded(*args, **kwargs):
        if role == "cashier":
            raise PermissionError(f"هاي العملية للمدير فقط: {fn.__name__}")
        return fn(*args, **kwargs)
    return guarded
