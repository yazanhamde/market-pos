from datetime import datetime, timezone, timedelta
from datetime import date as _date

JORDAN_TZ = timezone(timedelta(hours=3), name="Asia/Amman")


def _get_offset_minutes() -> int:
    try:
        from database.data_access import get_setting
        val = int(get_setting("time_offset_minutes", "0"))
        if abs(val) > 60:
            return 0
        return val
    except Exception:
        return 0


def jordan_now() -> datetime:
    offset = _get_offset_minutes()
    base = datetime.now(tz=timezone.utc).astimezone(JORDAN_TZ)
    if offset:
        base = base + timedelta(minutes=offset)
    return base


def jordan_today() -> _date:
    return jordan_now().date()


def jordan_now_str(fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    return jordan_now().strftime(fmt)


def jordan_today_str(fmt: str = "%Y-%m-%d") -> str:
    return jordan_today().strftime(fmt)


def jordan_timestamp_str() -> str:
    return jordan_now().strftime("%Y%m%d-%H%M%S")
