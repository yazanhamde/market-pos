import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from database import access
from ui.pos_screen import POSScreen


class FakePOS:
    _grant_admin = POSScreen._grant_admin
    _open_admin_dialog = POSScreen._open_admin_dialog
    _open_admin_screen = POSScreen._open_admin_screen

    def __init__(self, approve):
        self.current_user = {"role": "cashier", "username": "c1"}
        self.cart = []
        self._admin_approved = lambda title: approve


@pytest.fixture(autouse=True)
def cashier_role(monkeypatch):
    monkeypatch.setattr(access, "role", "cashier")


def test_wrong_password_opens_nothing():
    opened = []
    FakePOS(False)._open_admin_dialog("x", lambda: opened.append(1))
    FakePOS(False)._open_admin_screen("x", lambda: opened.append(1))
    assert opened == [] and access.role == "cashier"


def test_dialog_elevation_is_temporary_even_on_error():
    seen = []
    FakePOS(True)._open_admin_dialog("x", lambda: seen.append(access.role))
    assert seen == ["admin"] and access.role == "cashier"

    def boom():
        raise RuntimeError

    with pytest.raises(RuntimeError):
        FakePOS(True)._open_admin_dialog("x", boom)
    assert access.role == "cashier"
