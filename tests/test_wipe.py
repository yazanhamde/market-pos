import pytest

from database import access, data_access as d
from database.wipe import wipe
from tests.test_ui_screens import sell


def test_wipe_needs_closed_shift_and_keeps_users(shop):
    sell(shop)
    users = len(d.get_all_users())
    access.role = "cashier"
    with pytest.raises(PermissionError):
        wipe("all", shop["admin"]["id"])
    access.role = "admin"
    with pytest.raises(ValueError):
        wipe("all", shop["admin"]["id"])
    from database.db_setup import transaction
    with transaction() as conn:
        conn.execute("UPDATE shifts SET status = 'مقفول'")
    for scope in ("products", "reports", "all"):
        wipe(scope, shop["admin"]["id"])
    assert not d.get_all_orders()
    assert len(d.get_all_users()) == users
