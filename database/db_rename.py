import os
import sqlite3

PREVIOUS_DB_FILENAME = "market_pos.db"


def adopt_previous_db(db_path: str):
    previous = os.path.join(os.path.dirname(db_path), PREVIOUS_DB_FILENAME)
    if os.path.exists(db_path) or not os.path.exists(previous):
        return
    staging = db_path + ".copying"
    if os.path.exists(staging):
        os.remove(staging)
    src, dst = sqlite3.connect(previous), sqlite3.connect(staging)
    try:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("فشل فحص قاعدة البيانات بعد النسخ")
    finally:
        dst.close()
        src.close()
    os.replace(staging, db_path)
