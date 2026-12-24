import logging


import main
from database import access, data_access as d


def screen_of(window):
    return type(window.stack.currentWidget().widget()).__name__


def test_logging_writes_a_file(tmp_path, monkeypatch):
    from database import db_setup
    monkeypatch.setattr(db_setup, "APP_DATA_DIR", str(tmp_path))
    before = list(logging.getLogger().handlers)
    path = main.setup_logging()
    logging.getLogger("t").info("hi")
    for handler in [h for h in logging.getLogger().handlers if h not in before]:
        handler.close()
        logging.getLogger().removeHandler(handler)
    assert "hi" in open(path, encoding="utf-8").read()


def test_first_login_forces_password_change():
    window = main.MainWindow()
    assert screen_of(window) == "LoginScreen"
    window.handle_login_success(d.verify_login("admin", "admin123"))
    assert screen_of(window) == "ForcePasswordChangeScreen"


def test_admin_routes():
    window = main.MainWindow()
    window._continue_after_login(d.get_all_users()[0])
    assert screen_of(window) == "AdminScreen" and access.role == "admin"
    for show, name in ((window.show_products_management, "ProductsManagementScreen"),
                       (window.show_settings, "SettingsScreen"),
                       (window.show_reports, "ReportsScreen")):
        show()
        assert screen_of(window) == name


def test_cashier_routes():
    d.add_user("ك", "k", "1234x", "cashier")
    window = main.MainWindow()
    window._continue_after_login(d.get_all_users()[-1])
    assert screen_of(window) == "OpenShiftScreen"
    window.show_settings()
    assert screen_of(window) == "OpenShiftScreen"
    window.handle_shift_opened(d.open_shift(window.current_user["id"], 0))
    assert screen_of(window) == "POSScreen"
    window.handle_logout_request()
    assert screen_of(window) == "CloseShiftScreen"
