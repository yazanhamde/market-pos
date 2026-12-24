import json
from PySide6.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                              QFrame, QTableWidget,
                              QTableWidgetItem, QMessageBox, QInputDialog, QHeaderView, QLineEdit, QDialog)
from PySide6.QtCore import Qt
from ui.widgets import get_double_input
from database.totals import invoice_totals
from database.data_access import (get_tracked_quantity, get_setting, set_setting, get_product_options,
                                   get_quick_sale_product)

def _key_style(name, face, edge):
    return (f'QPushButton[key="{name}"] {{ background: {face}; color: white; border: none;'
            f' border-bottom: 4px solid {edge}; border-radius: 10px; }}'
            f'QPushButton[key="{name}"]:pressed {{ border-bottom-width: 1px; margin-top: 3px; }}')


CART_STYLE = (
    "QPushButton { padding: 5px 10px; font-size: 14px; font-weight: 700; }"
    "QLineEdit { padding: 4px 8px; }"
    "QFrame#lcd { background: #10241C; border: 3px solid #3E4A61; border-radius: 12px; }"
    "QFrame#lcd QLabel { background: transparent; color: #8FBFA5; }"
    "QFrame#lcd QLabel#totalLabel { color: #B8F5CF; font-size: 30px; font-weight: 800;"
    " font-family: 'Consolas', 'Segoe UI'; }"
    + _key_style("cash", "#2F7D5A", "#1F563D") + _key_style("card", "#3F6C9E", "#294A70")
    + _key_style("debt", "#A87A34", "#765421") + _key_style("plain", "#4A566E", "#303A4D")
    + _key_style("danger", "#9E5257", "#6E363A"))
from ui.pos_dialogs import VariantDialog, QuickSaleDialog


class PosCartMixin:
    def _build_cart_panel(self):
        dialog = QFrame()
        dialog.setObjectName("card")
        dialog.setFixedWidth(430)
        self._cart_dialog = dialog
        dialog.setStyleSheet(CART_STYLE)

        main_v = QVBoxLayout(dialog)
        main_v.setContentsMargins(12, 10, 12, 10)
        main_v.setSpacing(6)

        cart_title = QLabel("الفاتورة الحالية")
        cart_title.setObjectName("titleLabel")
        cart_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cart_title.setStyleSheet("font-size:18px; font-weight:bold; padding:6px;")
        main_v.addWidget(cart_title)

        self._dlg_cart_table = QTableWidget(0, 4)
        self._dlg_cart_table.setHorizontalHeaderLabels(["الصنف", "كمية", "سعر", "الإجمالي"])
        self._dlg_cart_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._dlg_cart_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._dlg_cart_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._dlg_cart_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._dlg_cart_table.verticalHeader().setVisible(False)
        self._dlg_cart_table.setAlternatingRowColors(True)
        self._dlg_cart_table.setMinimumHeight(80)
        self._dlg_cart_table.setStyleSheet("font-size:14px;")
        self._dlg_cart_table.clicked.connect(self._dlg_edit_quantity)
        main_v.addWidget(self._dlg_cart_table, stretch=1)

        line_actions_row = QHBoxLayout()
        remove_btn = QPushButton("حذف الصنف")
        remove_btn.clicked.connect(self._dlg_remove_selected)
        line_actions_row.addWidget(remove_btn)
        qty_edit_btn = QPushButton("الكمية")
        qty_edit_btn.clicked.connect(self._dlg_edit_selected_quantity)
        line_actions_row.addWidget(qty_edit_btn)
        discount_btn = QPushButton("خصم على الصنف")
        discount_btn.clicked.connect(self._dlg_discount_selected)
        line_actions_row.addWidget(discount_btn)
        main_v.addLayout(line_actions_row)

        customer_row = QHBoxLayout()
        self._dlg_name = QLineEdit()
        self._dlg_name.setPlaceholderText("اسم الزبون (اختياري)")
        self._dlg_name.setText(self.customer_name_input.text())
        self._dlg_name.textChanged.connect(lambda t: self.customer_name_input.setText(t))
        self._dlg_phone = QLineEdit()
        self._dlg_phone.setPlaceholderText("رقم الهاتف (اختياري)")
        self._dlg_phone.setText(self.customer_phone_input.text())
        self._dlg_phone.textChanged.connect(lambda t: self.customer_phone_input.setText(t))
        customer_row.addWidget(self._dlg_name)
        customer_row.addWidget(self._dlg_phone)
        main_v.addLayout(customer_row)


        totals_frame = QFrame()
        totals_frame.setObjectName("lcd")
        totals_v = QVBoxLayout(totals_frame)
        self._dlg_subtotal = QLabel("المجموع الفرعي: 0.000")
        self._dlg_tax = QLabel("الضريبة (حسب كل صنف): 0.000")
        self._dlg_total = QLabel("الإجمالي: 0.000")
        self._dlg_total.setObjectName("totalLabel")
        totals_v.addWidget(self._dlg_subtotal)
        totals_v.addWidget(self._dlg_tax)
        totals_v.addWidget(self._dlg_total)
        main_v.addWidget(totals_frame)

        hold_row = QHBoxLayout()
        for text, fn in (("تعليق", self.hold_invoice), ("المعلقة", self.resume_invoice)):
            b = QPushButton(text)
            b.setObjectName("navBtn")
            b.clicked.connect(fn)
            hold_row.addWidget(b)
        main_v.addLayout(hold_row)


        pay_row = QHBoxLayout()
        cash_btn = QPushButton("دفع كاش")
        cash_btn.setObjectName("successBtn")
        cash_btn.setMinimumHeight(40)
        cash_btn.clicked.connect(lambda: self.checkout("كاش"))
        card_btn = QPushButton("دفع شبكة")
        card_btn.setObjectName("successBtn")
        card_btn.setMinimumHeight(40)
        card_btn.clicked.connect(lambda: self.checkout("شبكة"))
        pay_row.addWidget(cash_btn)
        pay_row.addWidget(card_btn)
        debt_btn = QPushButton("دين")
        debt_btn.setMinimumHeight(40)
        debt_btn.clicked.connect(lambda: self.checkout("دين"))
        pay_row.addWidget(debt_btn)
        main_v.addLayout(pay_row)

        bottom_row = QHBoxLayout()
        quick_btn = QPushButton("بيع يدوي")
        quick_btn.clicked.connect(self.open_quick_sale_dialog)
        return_btn = QPushButton("مرتجع")
        return_btn.setObjectName("dangerBtn")
        return_btn.clicked.connect(self.open_return_invoice_dialog)
        clear_btn = QPushButton("إلغاء الفاتورة")
        clear_btn.setObjectName("dangerBtn")
        clear_btn.clicked.connect(self.clear_cart)
        bottom_row.addWidget(quick_btn)
        bottom_row.addWidget(return_btn)
        bottom_row.addWidget(clear_btn)
        main_v.addLayout(bottom_row)

        keys = {cash_btn: "cash", card_btn: "card", debt_btn: "debt",
                return_btn: "danger", clear_btn: "danger"}
        for b in dialog.findChildren(QPushButton):
            b.setProperty("key", keys.get(b, "plain"))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return dialog

    def _dlg_remove_selected(self):
        row = self._dlg_cart_table.currentRow()
        if row >= 0:
            del self.cart[row]
            self._rebuild_cart_dialog_table()
            self.refresh_cart_table()

    def _dlg_edit_selected_quantity(self):
        row = self._dlg_cart_table.currentRow()
        if not 0 <= row < len(self.cart):
            QMessageBox.information(self, "الكمية", "اختر الصنف من الفاتورة أولاً")
            return
        self._dlg_edit_quantity(self._dlg_cart_table.model().index(row, 1))

    def _dlg_discount_selected(self):
        row = self._dlg_cart_table.currentRow()
        if not 0 <= row < len(self.cart):
            QMessageBox.information(self, "خصم", "اختر الصنف من الفاتورة أولاً")
            return
        if not self._admin_approved("خصم على صنف"):
            return
        item = self.cart[row]
        kinds = {"نسبة %": "percent", "مبلغ": "fixed", "إلغاء الخصم": None}
        choice, ok = QInputDialog.getItem(self, "خصم", "نوع الخصم:", list(kinds), 0, False)
        if not ok:
            return
        kind, value = kinds[choice], 0
        if kind:
            maximum = 100 if kind == "percent" else item["quantity"] * item["unit_price"]
            value, ok = get_double_input(self, "خصم", "قيمة الخصم:", 0, 0, maximum, 3)
            if not ok:
                return
        item["line_discount_type"], item["line_discount_value"] = kind, value
        self._recalc_line_total(item)
        self.refresh_cart_table()

    def _dlg_edit_quantity(self, index):
        row = index.row()
        if row < 0 or row >= len(self.cart):
            return
        if index.column() != 1:
            return
        item = self.cart[row]
        new_qty, ok = get_double_input(
            self, "تعديل الكمية", f"الكمية الجديدة لـ \"{item['name']}\":",
            item["quantity"], 0.001, 9999, 3
        )
        if not ok:
            return
        new_qty = int(new_qty) if new_qty == int(new_qty) else round(new_qty, 3)
        available = get_tracked_quantity(item["product_id"])
        others = sum(i["quantity"] for i in self.cart
                     if i is not item and i["product_id"] == item["product_id"])
        if available is not None and others + new_qty > available:
            QMessageBox.warning(self, "المخزون", f"المتوفر {available:g} بس")
            return
        item["quantity"] = new_qty
        self._recalc_line_total(item)
        self._rebuild_cart_dialog_table()
        self.refresh_cart_table()

    def _recalc_line_total(self, item):
        base = item["quantity"] * item["unit_price"]
        discount_type = item.get("line_discount_type")
        discount_value = item.get("line_discount_value", 0) or 0
        if discount_type == "percent":
            discount_amount = round(base * (discount_value / 100), 3)
        elif discount_type == "fixed":
            discount_amount = min(discount_value, base)
        else:
            discount_amount = 0
        item["line_discount_amount"] = discount_amount
        item["line_total"] = round(base - discount_amount, 3)

    def _rebuild_cart_dialog_table(self):
        if not hasattr(self, '_dlg_cart_table') or self._dlg_cart_table is None:
            return
        t = self._dlg_cart_table
        t.setRowCount(len(self.cart))
        for i, item in enumerate(self.cart):
            off = item.get("line_discount_amount", 0)
            t.setItem(i, 0, QTableWidgetItem(item["name"] + (f" (خصم {off:.3f})" if off else "")))
            t.setItem(i, 1, QTableWidgetItem(str(item["quantity"])))
            t.setItem(i, 2, QTableWidgetItem(f"{item['unit_price']:.3f}"))
            t.setItem(i, 3, QTableWidgetItem(f"{item['line_total']:.3f}"))
        subtotal, tax, total, _ = invoice_totals(self.cart, self.discount_amount)
        self._dlg_subtotal.setText(f"المجموع الفرعي: {subtotal:.3f}")
        self._dlg_tax.setText(f"الضريبة: {tax:.3f}")
        self._dlg_total.setText(f"الإجمالي: {total:.3f}")

    def _add_weighed(self, product, kg):
        if product.get("track_quantity"):
            used = sum(i["quantity"] for i in self.cart if i["product_id"] == product["id"])
            if kg > (product.get("quantity") or 0) - used:
                QMessageBox.warning(self, "المخزون", "الوزن أكبر من الكمية المتوفرة")
                return
        self.cart.append({
            "product_id": product["id"], "name": product["name"], "quantity": kg,
            "unit_price": product["base_price"], "options_snapshot": "",
            "tax_percent": product.get("tax_percent", 0) or 0,
            "line_total": round(product["base_price"] * kg, 3),
        })
        self.refresh_cart_table()

    def _held(self):
        return json.loads(get_setting("held_invoices", "") or "[]")

    def hold_invoice(self):
        if not self.cart:
            return
        held = self._held()
        held.append({"time": self.clock_label.text(), "cart": self.cart,
                     "discount": self.discount_amount})
        set_setting("held_invoices", json.dumps(held, ensure_ascii=False))
        self.cart, self.discount_amount = [], 0
        self.refresh_cart_table()
        self.focus_barcode_input()

    def resume_invoice(self):
        held = self._held()
        if not held:
            QMessageBox.information(self, "الفواتير المعلقة", "ما في فواتير معلقة")
            return
        if self.cart:
            QMessageBox.warning(self, "تنبيه", "خلّص أو علّق الفاتورة الحالية أولاً")
            return
        names = [f"{n}. {h['time']} — {sum(i['line_total'] for i in h['cart']):.3f}"
                 for n, h in enumerate(held, 1)]
        choice, ok = QInputDialog.getItem(self, "الفواتير المعلقة", "اختر فاتورة:", names, 0, False)
        if not ok:
            return
        h = held.pop(names.index(choice))
        set_setting("held_invoices", json.dumps(held, ensure_ascii=False))
        self.cart, self.discount_amount = h["cart"], h["discount"]
        self.refresh_cart_table()
        self.focus_barcode_input()

    def add_to_cart(self, product):
        if product.get("track_quantity"):
            already_in_cart = sum(
                i["quantity"] for i in self.cart if i["product_id"] == product["id"]
            )
            available = (product.get("quantity") or 0) - already_in_cart
            if available <= 0:
                QMessageBox.warning(
                    self, "نفدت الكمية",
                    f"لا يوجد كمية متوفرة من \"{product['name']}\" بالمخزون.\n"
                    f"نفدت الكمية من هالمنتج، الرجاء تزويد المخزون أولاً."
                )
                return

        option_groups = get_product_options(product["id"])
        extra_price = 0
        options_snapshot = ""
        display_name = product["name"]
        if option_groups:
            dialog = VariantDialog(product, option_groups, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            extra_price, options_snapshot = dialog.get_selection()
            if options_snapshot:
                display_name = f"{product['name']} ({options_snapshot})"

        unit_price = product["base_price"] + extra_price

        for item in self.cart:
            if item["product_id"] == product["id"] and item.get("options_snapshot", "") == options_snapshot:
                item["quantity"] += 1
                self._recalc_line_total(item)
                self.refresh_cart_table()
                return

        self.cart.append({
            "product_id": product["id"],
            "name": display_name,
            "quantity": 1,
            "unit_price": unit_price,
            "options_snapshot": options_snapshot,
            "tax_percent": product.get("tax_percent", 0) or 0,
            "line_total": unit_price,
        })
        self.refresh_cart_table()
        self.focus_barcode_input()

    def open_quick_sale_dialog(self):
        dialog = QuickSaleDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name, price, qty, tax_percent = dialog.get_values()
        if price <= 0:
            QMessageBox.warning(self, "تنبيه", "لازم تدخل سعر أكبر من صفر")
            return
        quick_product_id = get_quick_sale_product()
        self.cart.append({
            "product_id": quick_product_id,
            "name": name,
            "quantity": qty,
            "unit_price": price,
            "options_snapshot": "بيع يدوي",
            "tax_percent": tax_percent,
            "line_total": price * qty,
        })
        self.refresh_cart_table()
        self.focus_barcode_input()

    def remove_selected_item(self):
        row = self.cart_table.currentRow()
        if row >= 0:
            del self.cart[row]
            self.refresh_cart_table()

    def refresh_cart_table(self):
        self.cart_table.setRowCount(len(self.cart))
        for i, item in enumerate(self.cart):
            self.cart_table.setItem(i, 0, QTableWidgetItem(item["name"]))
            self.cart_table.setItem(i, 1, QTableWidgetItem(str(item["quantity"])))
            self.cart_table.setItem(i, 2, QTableWidgetItem(f"{item['unit_price']:.3f}"))
            self.cart_table.setItem(i, 3, QTableWidgetItem(f"{item['line_total']:.3f}"))
        self.update_totals()
        if self._cart_dialog:
            self._rebuild_cart_dialog_table()

    def update_totals(self):
        subtotal, tax, total, _ = invoice_totals(self.cart, self.discount_amount)

        self.subtotal_label.setText(f"المجموع الفرعي: {subtotal:.3f}")
        self.tax_label.setText(f"الضريبة (حسب كل صنف): {tax:.3f}")
        self.total_label.setText(f"الإجمالي: {total:.3f}")
        return subtotal, tax, total

    def clear_cart(self):
        if not self.cart:
            return
        confirm = QMessageBox.question(self, "تأكيد", "هل متأكد من إلغاء الفاتورة الحالية؟")
        if confirm == QMessageBox.StandardButton.Yes:
            self.cart = []
            self.discount_amount = 0
            self.refresh_cart_table()
