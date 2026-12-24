import pytest
from PySide6.QtWidgets import QDialog

from database import data_access as d, debts, suppliers
from ui import products_screen as ps
from ui.admin_screen import AdminScreen
from ui.close_result_dialog import CloseResultDialog
from ui.debts_dialog import DebtsDialog
from ui.expense_dialog import ExpenseDialog
from ui.extra_reports_tabs import build_tabs
from ui.force_password_screen import ForcePasswordChangeScreen
from ui.login_screen import LoginScreen
from ui.reports_screen import ReportsScreen
from ui.settings_screen import SettingsScreen
from ui.shift_screen import CloseShiftScreen, OpenShiftScreen
from ui.suppliers_dialog import MoneyDialog, SuppliersDialog
from ui.users_dialog import UsersDialog
from conftest import sell


def test_login(dialogs):
    users = []
    screen = LoginScreen(users.append)
    screen.handle_login()
    screen.username_input.setText("admin")
    screen.password_input.setText("bad")
    screen.handle_login()
    screen.password_input.setText("admin123")
    screen.handle_login()
    assert [u["username"] for u in users] == ["admin"] and len(dialogs.messages) == 2


def test_forced_password_rules():
    done = []
    screen = ForcePasswordChangeScreen(d.get_all_users()[0], done.append)
    for first, second in (("1", "1"), ("abcd", "abce"), ("admin123", "admin123")):
        screen.new_password.setText(first)
        screen.confirm_password.setText(second)
        screen.handle_submit()
    assert done == []
    screen.new_password.setText("good99")
    screen.confirm_password.setText("good99")
    screen.handle_submit()
    assert done and d.verify_login("admin", "good99")


def test_users_dialog(dialogs):
    dialog = UsersDialog(d.get_all_users()[0])
    dialogs.texts, dialogs.items = ["ليلى", "laila", "pass1"], ["كاشير"]
    dialog.add()
    assert d.username_exists("laila")
    dialog.list.setCurrentRow(1)
    dialog.toggle()
    assert d.get_all_users()[1]["is_active"] == 0
    dialog.list.setCurrentRow(1)
    dialogs.texts = ["pass2"]
    dialog.reset()
    dialog.delete()
    assert not d.username_exists("laila")
    dialog.list.setCurrentRow(0)
    dialog.delete()
    dialog.toggle()
    assert d.get_all_users()[0]["is_active"] == 1


def test_settings_save_and_validate():
    screen = SettingsScreen(d.get_all_users()[0], lambda: None)
    screen.store_name_input.setText("")
    screen.handle_save()
    screen.store_name_input.setText("محلي")
    screen.scale_input.setText("bad")
    screen.handle_save()
    assert d.get_setting("store_name") != "محلي"
    screen.scale_input.setText("2?IIIIIWWWWWC")
    screen.handle_save()
    screen.handle_test_print()
    assert d.get_setting("store_name") == "محلي"


def test_products_screen(shop):
    screen = ps.ProductsManagementScreen(shop["admin"], lambda: None)
    screen.new_cat_input.setText("معلبات")
    screen.add_new_category()
    assert len(d.get_categories()) == 2
    screen.product_name_input.setText("تونا")
    screen.price_input.setValue(1.25)
    screen.add_new_product()
    assert d.search_products_by_name("تونا")[0]["base_price"] == 1.25

    screen.products_table.setCurrentCell(0, 0)
    screen.load_selected()
    screen.price_input.setValue(2)
    screen.edit_selected_product()
    assert d.search_products_by_name("حليب")[0]["base_price"] == 2
    screen.products_table.setCurrentCell(0, 0)
    screen.toggle_selected_product()
    screen.products_table.setCurrentCell(0, 0)
    screen.delete_selected_product()
    assert d.get_tracked_quantity(shop["milk"]) == 10
    screen.clear_form()
    screen.edit_selected_product()
    screen.adjust_selected_product_quantity()


def test_options_and_barcode_dialogs(shop):
    product = d.get_all_products_flat()[0]
    options = ps.OptionsManagerDialog(product)
    options.new_group_input.setText("الحجم")
    options.add_group()
    options.groups_list.setCurrentRow(0)
    options.new_value_name.setText("كبير")
    options.add_value()
    assert d.get_product_options(product["id"])[0]["values"]
    options.groups_list.setCurrentRow(0)
    options.delete_group()
    assert d.get_product_options(product["id"]) == []

    barcodes = ps.ExtraBarcodesDialog(product)
    barcodes.add_scanned("5555")
    assert barcodes.table.rowCount() == 1
    barcodes.add_barcode()
    barcodes.delete_barcode(d.get_product_barcodes(product["id"])[0]["id"])
    assert barcodes.table.rowCount() == 0


def test_debts_dialog(dialogs, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    dialog = DebtsDialog(None)
    dialogs.texts = ["سامي", "079"]
    dialog.new_customer()
    monkeypatch.setattr(QInputDialog, "getDouble", lambda *a, **k: (5.0, True))
    dialogs.texts = [""]
    dialog.record(1)
    assert debts.customers()[0]["fils"] == 5000
    dialogs.items, dialogs.texts = ["شبكة"], [""]
    dialog.record(-1)
    assert debts.customers()[0]["fils"] == 0
    dialog.undo()
    assert debts.customers()[0]["fils"] == 5000


def test_suppliers_dialog(dialogs, monkeypatch):
    dialog = SuppliersDialog()
    dialog.save()
    dialog.name.setText("شركة")
    dialog.days[5].setChecked(True)
    dialog.save()
    dialog.list.setCurrentRow(0)

    def fill(money):
        if money.balance is None:
            money.total.setValue(10)
            money.paid.setValue(4)
        else:
            money.pay_full()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(MoneyDialog, "exec", fill)
    dialog.invoice()
    supplier = suppliers.all_suppliers()[0]["id"]
    assert suppliers.balances()[supplier] == 6000
    dialog.pay()
    assert suppliers.balances()[supplier] == 0
    dialog.undo()
    assert suppliers.balances()[supplier] == 6000
    dialog.delete()
    assert dialogs.said("ذمة")


def test_money_dialog_refuses_drawer_without_shift(dialogs):
    money = MoneyDialog("x")
    money.accept()
    money.total.setValue(5)
    money.pay_full()
    money.source.setCurrentIndex(1)
    money.accept()
    assert dialogs.said("ما في شِفت")


def test_expense_dialog(shop):
    dialog = ExpenseDialog(shop["admin"])
    dialog.accept()
    dialog.desc.setText("أكياس")
    dialog.amount.setValue(2)
    dialog.accept()
    assert d.close_shift(shop["shift"], 18, 1)["expenses_total"] == 2


def test_shift_screens(shop):
    opened, closed = [], []
    OpenShiftScreen(shop["admin"], opened.append).start_shift()
    sell(shop)
    screen = CloseShiftScreen(shop["admin"], shop["shift"], lambda: closed.append(1))
    screen.actual_cash_input.setValue(21)
    screen.do_close()
    assert opened and closed and d.get_shift_detail(shop["shift"])["shift"]["cash_difference"] == 0


@pytest.mark.parametrize("difference", [0, -2, 3])
def test_close_result_dialog(difference):
    result = dict.fromkeys(("debt_cash", "expenses_total", "supplier_cash", "refund_cash",
                            "expected", "actual", "network_total"), 0)
    assert CloseResultDialog({**result, "difference": difference})


def test_admin_screen_builds_and_toggles_theme(shop):
    screen = AdminScreen(shop["admin"], *[lambda: None] * 4)
    screen.toggle_theme()
    assert d.get_setting("dark_mode") == "1"
    screen.toggle_theme()
    screen.do_return()


def test_reports_screen_loads_and_exports_everything(shop, dialogs, tmp_path, monkeypatch):
    import ui.reports_screen as rs
    sell(shop)
    monkeypatch.setattr(rs, "_pick_save_path", lambda parent, name: str(tmp_path / "out.xlsx"))
    screen = ReportsScreen(shop["admin"], lambda: None)
    for name in ("daily", "monthly", "shifts", "inventory", "inventory_sales", "profit_loss"):
        getattr(screen, f"load_{name}_report")()
        getattr(screen, f"export_{name}_report")()
        assert (tmp_path / "out.xlsx").exists(), name
        (tmp_path / "out.xlsx").unlink()
    screen.show_daily_profit_loss()
    screen.show_monthly_profit_loss()
    screen.shifts_table.setCurrentCell(0, 0)
    screen.show_shift_detail()


def test_extra_report_tabs(shop, dialogs, tmp_path):
    sell(shop)
    dialogs.save_path = str(tmp_path / "x.xlsx")
    tabs = build_tabs(shop["admin"])
    for tab, _ in tabs:
        tab.load()
        tab.export()
    expenses = tabs[0][0]
    expenses.add()
    expenses.desc.setText("كهربا")
    expenses.amount.setValue(4)
    expenses.add()
    assert expenses.table.rowCount() == 1
    expenses.table.setCurrentCell(0, 0)
    expenses.remove()
    assert expenses.table.rowCount() == 0
