import math
import time

MAX_ATTEMPTS = 5
LOCK_SECONDS = 60


class TooManyAttempts(Exception):
    def __init__(self, seconds):
        self.seconds = seconds
        super().__init__(f"محاولات كثيرة خاطئة. انتظر {seconds} ثانية وجرّب.")


def ensure_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS auth_attempts (
        scope TEXT PRIMARY KEY, fails INTEGER NOT NULL DEFAULT 0,
        locked_until REAL NOT NULL DEFAULT 0)""")


def check(conn, scope):
    row = conn.execute("SELECT locked_until FROM auth_attempts WHERE scope = ?", (scope,)).fetchone()
    if row:
        remaining = math.ceil(row[0] - time.time())
        if remaining > 0:
            raise TooManyAttempts(min(remaining, LOCK_SECONDS))


def record_failure(conn, scope):
    row = conn.execute("SELECT fails FROM auth_attempts WHERE scope = ?", (scope,)).fetchone()
    fails = (row[0] if row else 0) + 1
    locked = fails >= MAX_ATTEMPTS
    conn.execute("INSERT OR REPLACE INTO auth_attempts (scope, fails, locked_until) VALUES (?, ?, ?)",
                 (scope, 0 if locked else fails, time.time() + LOCK_SECONDS if locked else 0))
    return locked


def reset(conn, scope):
    conn.execute("DELETE FROM auth_attempts WHERE scope = ?", (scope,))
