import pytest
from PySide6.QtWidgets import QDialog

import ui.pos_cart
import ui.pos_checkout
import ui.pos_screen as ps
from ui.all_invoices_dialog import AllInvoicesDialog
from ui.pos_dialogs import QuickSaleDialog, VariantDialog
from ui.return_dialog import ReturnInvoiceDialog
from database import data_access as d, debts


@pytest.fixture
def pos(shop, monkeypatch):
    printed, drawer = [], []
    monkeypatch.setattr(ui.pos_checkout, "print_receipt", lambda order, **k: (printed.append(order) or (True, "")))
    monkeypatch.setattr(ui.pos_checkout, "open_cash_drawer", lambda **k: drawer.append(1) or True)
    screen = ps.POSScreen(shop["admin"], shop["shift"], lambda: None)
    screen.printed, screen.drawer, screen.shop = printed, drawer, shop
    return screen


def add(pos, name):
    pos.add_to_cart(d.search_products_by_name(name)[0])


def pay(pos, monkeypatch, amount=None):
    for module in (ui.pos_cart, ui.pos_checkout):
        monkeypatch.setattr(module, "get_double_input",
                            lambda *a, **k: (a[3] if amount is None else amount, True))


def test_cart_totals_and_merge(pos):
    add(pos, "حليب")
    add(pos, "حليب")
    add(pos, "خبز")
    assert [i["quantity"] for i in pos.cart] == [2, 1]
    assert pos.update_totals() == (2.5, 0.32, 2.82)


def test_line_discount_survives_quantity_change(pos):
    add(pos, "حليب")
    pos.cart[0].update(line_discount_type="percent", line_discount_value=50)
    add(pos, "حليب")
    assert pos.cart[0]["line_total"] == 1.0
    pos.cart[0].update(line_discount_type="fixed", line_discount_value=5)
    pos._recalc_line_total(pos.cart[0])
    assert pos.cart[0]["line_total"] == 0


def test_cash_checkout(pos, monkeypatch, dialogs):
    add(pos, "حليب")
    pay(pos, monkeypatch, 2)
    pos.checkout("كاش")
    order = d.get_all_orders()[0]
    assert order["total_amount"] == 1.16 and pos.cart == [] and pos.printed and pos.drawer
    assert dialogs.said("0.84")


def test_short_payment_is_refused(pos, monkeypatch):
    add(pos, "حليب")
    pay(pos, monkeypatch, 1)
    pos.checkout("كاش")
    assert d.get_all_orders() == [] and pos.cart


def test_card_and_debt_checkout(pos, dialogs):
    add(pos, "خبز")
    pos.checkout("شبكة")
    add(pos, "خبز")
    dialogs.items = ["سامي"]
    pos.checkout("دين")
    assert len(d.get_all_orders()) == 2 and debts.customers()[0]["fils"] == 500
    assert not pos.drawer


def test_empty_cart_checkout(pos, dialogs):
    pos.checkout("كاش")
    assert d.get_all_orders() == [] and dialogs.messages


def test_hold_and_resume(pos, dialogs):
    add(pos, "خبز")
    pos.hold_invoice()
    assert pos.cart == []
    held = pos._held()[0]
    dialogs.items = [f"1. {held['time']} — 0.500"]
    pos.resume_invoice()
    assert len(pos.cart) == 1 and pos._held() == []


def test_barcode_scan_and_weighed_item(pos):
    pos.barcode_input.setText("222")
    pos.handle_barcode_scan()
    assert pos.cart[0]["name"] == "خبز"
    pos.barcode_input.setText("000000")
    pos.handle_barcode_scan()
    assert not pos.scan_banner.isHidden()
    d.add_product(pos.shop["category"], "جبنة", 4.0, barcode="00042")
    body = "200004200500"
    from utils.scale import check_digit
    pos.barcode_input.setText(body + check_digit(body))
    pos.handle_barcode_scan()
    assert pos.cart[-1]["quantity"] == 0.5 and pos.cart[-1]["line_total"] == 2.0


def test_out_of_stock_is_not_added(pos, dialogs):
    d.set_product_quantity(pos.shop["milk"], 0, 1)
    add(pos, "حليب")
    assert pos.cart == [] and dialogs.messages


def test_search_remove_and_clear(pos):
    pos.handle_quick_search("حل")
    pos.handle_search_result_clicked(pos.search_results_list.item(0))
    pos.cart_table.setCurrentCell(0, 0)
    pos.remove_selected_item()
    assert pos.cart == []
    add(pos, "خبز")
    pos.clear_cart()
    assert pos.cart == []
    pos.refresh_today_stats()
    pos.open_drawer_manual()
    pos.reprint_last_invoice()


def test_variant_and_quick_sale_dialogs(shop):
    groups = [{"id": 1, "name": "الحجم", "values": [{"id": 1, "name": "كبير", "extra_price": 0.5}]}]
    assert VariantDialog({"name": "x"}, groups).get_selection() == (0.5, "الحجم: كبير")
    quick = QuickSaleDialog()
    quick.price_input.setValue(3)
    assert quick.get_values() == ("صنف يدوي", 3.0, 1, 0.0)


def test_return_dialog(pos, monkeypatch):
    add(pos, "خبز")
    pos.checkout("شبكة")
    dialog = ReturnInvoiceDialog(pos.current_shift_id)
    dialog.recent_list.setCurrentRow(0)
    order = dialog.found_order
    assert order
    dialog._filter("لا يوجد")
    assert dialog.found_order is None
    dialog.order_number_input.setText(order["order_number"])
    dialog.search_order()
    assert dialog.found_order["id"] == order["id"]

    def accept(self):
        self.recent_list.setCurrentRow(0)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(ReturnInvoiceDialog, "exec", accept)
    pos.open_return_invoice_dialog()
    assert d.get_all_orders()[0]["status"] == "مرتجعة"


def test_all_invoices_dialog(pos, dialogs, tmp_path):
    add(pos, "خبز")
    pos.checkout("شبكة")
    dialog = AllInvoicesDialog(pos.current_user)
    assert dialog.table.rowCount() == 1
    dialog._view_details()
    dialog.table.setCurrentCell(0, 0)
    dialog._view_details()
    dialog._update_selection_label()
    dialogs.texts = ["خطأ"]
    dialog._cancel_selected()
    assert [o["status"] for o in d.get_all_orders()] == ["ملغاة"]
