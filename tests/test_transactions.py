import sqlite3

import pytest

from conftest import line, sell
from database import data_access as d, db_setup, orders


@pytest.fixture
def opened(monkeypatch):
    connections = []
    real = db_setup.get_connection

    def tracking():
        connections.append(real())
        return connections[-1]

    monkeypatch.setattr(db_setup, "get_connection", tracking)
    return connections


def assert_all_closed(connections):
    assert connections
    for conn in connections:
        with pytest.raises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")


def test_failed_order_leaves_nothing_behind(shop, opened):
    broken = line(shop["bread"])
    del broken["name"]
    with pytest.raises(KeyError):
        d.create_order(shop["shift"], 1, [line(shop["milk"], 2), broken])
    assert_all_closed(opened)
    assert d.get_all_orders() == [] and d.get_tracked_quantity(shop["milk"]) == 10
    assert sell(shop)


def test_failed_cancel_and_audit_roll_back_together(shop, opened, monkeypatch):
    order = sell(shop, line(shop["milk"], 2))

    def fail(*a, **k):
        raise RuntimeError("انقطاع")

    monkeypatch.setattr(orders, "log_action", fail)
    with pytest.raises(RuntimeError):
        d.cancel_order(order, 1, "غلط")
    assert_all_closed(opened)
    assert d.get_order_with_items(order)["status"] == "مكتملة"
    assert d.get_tracked_quantity(shop["milk"]) == 8


def test_read_error_closes_connection(opened):
    with pytest.raises(sqlite3.Error):
        d.get_setting(object())
    assert_all_closed(opened)
