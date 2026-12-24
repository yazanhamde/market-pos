import logging
import os
import sqlite3
from datetime import datetime

from utils.app_info import APP_ID

logger = logging.getLogger("market_pos.migrations")


def _add_auth_attempts(conn):
    from database import throttle
    throttle.ensure_schema(conn)


def _add_cancelled_at(conn):
    if "cancelled_at" not in [r[1] for r in conn.execute("PRAGMA table_info(orders)")]:
        conn.execute("ALTER TABLE orders ADD COLUMN cancelled_at TEXT")


def _money_to_fils(conn):
    from database.money_migration import money_to_fils
    money_to_fils(conn)


MIGRATIONS = [(1, _add_auth_attempts), (2, _add_cancelled_at), (3, _money_to_fils)]


def _backup_before(db_path: str, version: int):
    folder = os.path.join(os.path.dirname(db_path), "backups", "premigration")
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = os.path.join(folder, f"{APP_ID}_v{version}_{stamp}.db")
    src, dst = sqlite3.connect(db_path), sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return target


def run_migrations(db_path: str):
    conn = sqlite3.connect(db_path, timeout=10, isolation_level=None)
    try:
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        pending = [m for m in MIGRATIONS if m[0] > current]
        if not pending:
            return
        logger.info(f"نسخة احتياطية قبل الترحيل: {_backup_before(db_path, current)}")
        for version, step in pending:
            conn.execute("BEGIN IMMEDIATE")
            try:
                step(conn)
                conn.execute(f"PRAGMA user_version = {int(version)}")
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
    finally:
        conn.close()
