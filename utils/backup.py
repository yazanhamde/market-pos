import logging
import os
import shutil
import sqlite3
import tempfile

from utils.time_utils import jordan_now_str, jordan_today_str
from database import access
from database.db_setup import DB_PATH, APP_DATA_DIR, create_database, get_connection, log_action
from database.data_access import get_setting, set_setting
from utils.app_info import BACKUP_PREFIX

logger = logging.getLogger("market_pos.backup")

BACKUP_DIR = os.path.join(APP_DATA_DIR, "backups")
KEEP = 60
REQUIRED_TABLES = {"users", "orders", "order_items", "products", "shifts", "settings"}


def _copy_db(source, target):
    src, dst = sqlite3.connect(source), sqlite3.connect(target)
    try:
        src.backup(dst)
        dst.execute("PRAGMA journal_mode = DELETE")
    finally:
        dst.close()
        src.close()


def _check_integrity(path):
    conn = sqlite3.connect(path)
    try:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("ملف النسخة تالف")
    finally:
        conn.close()


def _prune(folder):
    ours = sorted(f for f in os.listdir(folder) if f.startswith(BACKUP_PREFIX) and f.endswith(".db"))
    while len(ours) > KEEP:
        os.remove(os.path.join(folder, ours.pop(0)))


def run_backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    timestamp = jordan_now_str("%Y-%m-%d_%H-%M-%S")
    backup_file = os.path.join(BACKUP_DIR, f"{BACKUP_PREFIX}{timestamp}.db")
    part = backup_file + ".part"
    try:
        _copy_db(DB_PATH, part)
        os.replace(part, backup_file)
    finally:
        if os.path.exists(part):
            os.remove(part)
    set_setting("last_backup", timestamp)
    _prune(BACKUP_DIR)
    return backup_file


def copy_to_external(backup_file):
    folder = get_setting("backup_external_dir", "").strip()
    if not folder:
        return None
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"المجلد مش موجود (الفلاشة موصولة؟): {folder}")
    target = os.path.join(folder, os.path.basename(backup_file))
    part = target + ".part"
    try:
        shutil.copyfile(backup_file, part)
        _check_integrity(part)
        os.replace(part, target)
    finally:
        if os.path.exists(part):
            os.remove(part)
    _prune(folder)
    return target


def backup_now():
    error = ""
    try:
        path = run_backup()
    except Exception as e:
        error = f"فشل النسخ الاحتياطي: {e}"
    else:
        try:
            copy_to_external(path)
        except Exception as e:
            error = f"فشل النسخ للمجلد الخارجي: {e}"
    if error:
        logger.error(error)
    try:
        set_setting("backup_error", f"{jordan_now_str('%Y-%m-%d %H:%M')} — {error}" if error else "")
    except Exception:
        logger.exception("ما قدرنا نحفظ حالة النسخ الاحتياطي")
    return not error, error


def _validate(path):
    try:
        _check_integrity(path)
        conn = sqlite3.connect(path)
        try:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not REQUIRED_TABLES <= tables:
                raise ValueError("الملف مش نسخة من هاد البرنامج")
            if not conn.execute("SELECT 1 FROM users WHERE role='admin' AND is_active=1").fetchone():
                raise ValueError("النسخة ما فيها مدير فعّال")
        finally:
            conn.close()
    except sqlite3.DatabaseError:
        raise ValueError("الملف مش قاعدة بيانات سليمة")


@access.admin_only
def restore_backup(source, admin_name=""):
    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM shifts WHERE status = 'مفتوح'").fetchone():
            raise ValueError("في شِفت مفتوح. اقفل كل الشِفتات قبل الاسترجاع.")
    finally:
        conn.close()
    safety_dir = os.path.join(BACKUP_DIR, "prerestore")
    os.makedirs(safety_dir, exist_ok=True)
    safety = os.path.join(safety_dir, f"before_restore_{jordan_now_str('%Y-%m-%d_%H-%M-%S')}.db")
    with tempfile.TemporaryDirectory() as tmp:
        staged = os.path.join(tmp, "restore.db")
        shutil.copyfile(source, staged)
        _validate(staged)
        _copy_db(DB_PATH, safety)
        try:
            _copy_db(staged, DB_PATH)
            create_database()
        except Exception:
            _copy_db(safety, DB_PATH)
            raise
    log_action(None, "استرجاع نسخة احتياطية",
               f"الملف={os.path.basename(source)} بواسطة={admin_name}")
    return safety


def should_backup_today():
    return get_last_backup_date() != jordan_today_str()


def get_last_backup_date():
    return get_setting("last_backup", "").split("_")[0]
