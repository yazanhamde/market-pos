import sqlite3
from database.db_rename import adopt_previous_db


def test_previous_data_is_copied_once(tmp_path):
    old, new = tmp_path / "market_pos.db", tmp_path / "supermarket_pos.db"
    with sqlite3.connect(old) as c:
        c.execute("CREATE TABLE t (x)")
        c.execute("INSERT INTO t VALUES (1)")
    adopt_previous_db(str(new))
    with sqlite3.connect(new) as c:
        c.execute("INSERT INTO t VALUES (2)")
    adopt_previous_db(str(new))
    assert sqlite3.connect(new).execute("SELECT COUNT(*) FROM t").fetchone()[0] == 2
    assert old.exists()
