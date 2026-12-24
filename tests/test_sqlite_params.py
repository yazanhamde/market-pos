import warnings

from conftest import sell
from database import data_access as d, extra_reports


def test_queries_raise_no_sqlite_deprecation_warnings(shop):
    sell(shop)
    today = d.jordan_today_str()
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        assert d.get_shift_detail(shop["shift"])["summary"]["orders_count"] == 1
        extra_reports.debt_summary(today, today)
        extra_reports.dead_stock(today)
