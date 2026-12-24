import sqlite3

import pytest
from database import db_setup, migrations, refunds
from database.db_rename import PREVIOUS_DB_FILENAME, adopt_previous_db


def query(path, sql):
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def test_schema_is_complete_consistent_and_rerunnable(db):
    db_setup.create_database()
    tables = {r[0] for r in query(db, "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "products", "orders", "order_items", "shifts", "expenses", "debt_entries"} <= tables
    assert query(db, "PRAGMA integrity_check") == [("ok",)]
    assert query(db, "PRAGMA foreign_key_check") == []
    assert query(db, "SELECT COUNT(*) FROM users") == [(1,)]
    assert "refund_shift_id" in [r[1] for r in query(db, "PRAGMA table_info(orders)")]


def test_refund_column_is_added_to_old_orders_table():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE orders (id INTEGER)")
    refunds.ensure_schema(conn)
    refunds.ensure_schema(conn)
    assert [r[1] for r in conn.execute("PRAGMA table_info(orders)")] == ["id", "refund_shift_id"]


def test_migration_backs_up_then_applies_once(db, monkeypatch):
    calls = []
    monkeypatch.setattr(migrations, "MIGRATIONS", [(99, lambda conn: calls.append(1))])
    migrations.run_migrations(db)
    migrations.run_migrations(db)
    assert calls == [1] and query(db, "PRAGMA user_version") == [(99,)]


def test_failed_migration_rolls_back(db, monkeypatch):
    def step(conn):
        conn.execute("CREATE TABLE half (x)")
        raise RuntimeError("x")

    before = query(db, "PRAGMA user_version")
    monkeypatch.setattr(migrations, "MIGRATIONS", [(99, step)])
    with pytest.raises(RuntimeError):
        migrations.run_migrations(db)
    assert query(db, "SELECT name FROM sqlite_master WHERE name='half'") == []
    assert query(db, "PRAGMA user_version") == before


def test_previous_database_is_not_copied_over_existing(tmp_path):
    (tmp_path / PREVIOUS_DB_FILENAME).write_bytes(b"old")
    target = tmp_path / "new.db"
    target.write_bytes(b"keep")
    adopt_previous_db(str(target))
    assert target.read_bytes() == b"keep"
