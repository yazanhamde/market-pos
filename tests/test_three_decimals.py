import ui.pos_checkout
from conftest import line
from database import data_access as d
from database.totals import invoice_totals
from ui.expense_dialog import ExpenseDialog
from ui.pos_screen import POSScreen
from ui.products_screen import ProductsManagementScreen
from ui.widgets import AmountInputDialog


def test_totals_keep_fils():
    assert invoice_totals([{"line_total": 0.125}]) == (0.125, 0.0, 0.125, [0.0])
    assert invoice_totals([{"line_total": 0.35, "tax_percent": 16}])[1:3] == (0.056, 0.406)


def test_inputs_accept_three_decimals(shop):
    products = ProductsManagementScreen(shop["admin"], lambda: None)
    assert products.price_input.decimals() == products.cost_input.decimals() == 3
    assert AmountInputDialog(value=0.125).value() == 0.125
    assert ExpenseDialog(shop["admin"]).amount.decimals() == 3


def test_sale_of_125_fils_is_saved_and_shown(shop, monkeypatch, dialogs):
    monkeypatch.setattr(ui.pos_checkout, "print_receipt", lambda *a, **k: (True, ""))
    monkeypatch.setattr(ui.pos_checkout, "open_cash_drawer", lambda **k: True)
    monkeypatch.setattr(ui.pos_checkout, "get_double_input", lambda *a, **k: (0.25, True))
    d.add_product(shop["category"], "علكة", 0.125)
    screen = POSScreen(shop["admin"], shop["shift"], lambda: None)
    screen.add_to_cart(d.search_products_by_name("علكة")[0])
    screen.checkout("كاش")
    order = d.get_all_orders()[0]
    assert order["total_amount"] == 0.125
    assert dialogs.said("0.125")
    assert d.close_shift(shop["shift"], 20.125, 1)["difference"] == 0
