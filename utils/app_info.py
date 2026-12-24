import os
import sys

DISPLAY_NAME = "ماركت"
ENGLISH_NAME = "Market POS"
APP_ID = "market_pos"
DB_FILENAME = "supermarket_pos.db"
BACKUP_PREFIX = "supermarket_pos_backup_"


def get_base_data_dir() -> str:
    if sys.platform == "win32":
        return os.environ.get("APPDATA") or os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    return os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")


def is_dev_mode() -> bool:
    return os.environ.get("MARKET_POS_DEV") == "1"
