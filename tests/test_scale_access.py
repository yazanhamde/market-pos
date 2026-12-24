import pytest
from database import access, data_access as d
from utils.scale import parse_scale, check_digit, DEFAULT_FORMAT


def test_scale():
    body = "20" + "00012" + "01500"
    good = body + check_digit(body)
    assert parse_scale(good, DEFAULT_FORMAT) == ("00012", 1500)
    with pytest.raises(ValueError):
        parse_scale(body + str((int(good[-1]) + 1) % 10), DEFAULT_FORMAT)


def test_cashier_blocked(monkeypatch):
    monkeypatch.setattr(access, "role", "cashier")
    for call in (lambda: d.delete_product(1), lambda: d.set_setting("store_name", "x")):
        with pytest.raises(PermissionError):
            call()
