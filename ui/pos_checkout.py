import logging
from PySide6.QtWidgets import (QVBoxLayout, QLabel, QPushButton,
                              QTableWidget,
                              QTableWidgetItem, QMessageBox, QInputDialog, QHeaderView, QDialog)
from PySide6.QtCore import Qt
from ui.invoice_dialog import show_invoice
from database import debts
from ui.widgets import get_double_input
from database.data_access import (create_order, InsufficientStockError, get_setting, get_order_with_items, get_or_create_customer,
                                   get_orders_for_shift, get_shift_summary,
                                   return_order)
from utils.app_info import DISPLAY_NAME
from utils import cash_drawer
from utils.cash_drawer import open_cash_drawer
from utils.printer import print_receipt
from ui.return_dialog import ReturnInvoiceDialog


class PosCheckoutMixin:
    def reprint_last_invoice(self):
        if not self._last_order_id:
            QMessageBox.information(self, "طباعة", "ما في فاتورة مكتملة بعد لطباعتها.")
            return
        order_data = get_order_with_items(self._last_order_id)
        if not order_data:
            return
        store_name = get_setting("store_name", DISPLAY_NAME)
        footer = get_setting("receipt_footer", "شكراً لزيارتكم")
        success, msg = print_receipt(
            order_data, store_name=store_name,
            tax_percent=float(get_setting("tax_percent", "16")), footer=footer,
            printer_port=get_setting("printer_port", "") or None,
            printer_name=get_setting("printer_name", "") or None,
        )
        if not success:
            QMessageBox.warning(self, "تنبيه طباعة", msg)

    def refresh_today_stats(self):
        stats = get_shift_summary(self.current_shift_id)
        self.today_stats_label.setText(
            f"مبيعات الشِفت: {stats['total_sales']:.3f} | عدد الفواتير: {stats['orders_count']}"
        )

    def open_drawer_manual(self):
        opened = open_cash_drawer(
            printer_port=get_setting("printer_port", "") or None,
            printer_name=get_setting("printer_name", "") or None,
        )
        if not opened:
            QMessageBox.information(
                self, "درج الكاش",
                f"ما قدرنا نفتح الدرج.\nالسبب: {cash_drawer.last_error}"
            )

    def open_return_invoice_dialog(self):
        dialog = ReturnInvoiceDialog(self.current_shift_id, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            order, reason = dialog.get_result()
            if not order:
                return
            confirm = QMessageBox.question(
                self, "تأكيد الاسترجاع",
                f"متأكدة إنك بدك تسترجعي الفاتورة رقم {order['order_number']}\n"
                f"بقيمة {order['total_amount']:.3f}؟\nهاد الإجراء بيرجّع المخزون وما بينعكس بعدين.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
            success, msg = return_order(order["id"], self.current_user["id"], reason)
            if success:
                QMessageBox.information(self, "تم الاسترجاع", msg)
                self.refresh_today_stats()
            else:
                QMessageBox.warning(self, "تعذّر الاسترجاع", msg)

    def show_my_invoices(self):
        orders = get_orders_for_shift(self.current_shift_id, self.current_user["id"])
        dialog = QDialog(self)
        dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        dialog.setWindowTitle("فواتيري اليوم (الشِفت الحالي)")
        dialog.resize(650, 450)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(f"عدد الفواتير: {len(orders)}"))

        table = QTableWidget(len(orders), 5)
        table.setHorizontalHeaderLabels(["رقم الفاتورة", "الوقت", "الزبون", "الإجمالي", "الحالة"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setVisible(False)
        table.setAlternatingRowColors(True)
        for i, o in enumerate(orders):
            table.setItem(i, 0, QTableWidgetItem(o["order_number"]))
            table.setItem(i, 1, QTableWidgetItem(o["created_at"]))
            cust = o.get("customer_name") or o.get("customer_phone") or "-"
            table.setItem(i, 2, QTableWidgetItem(cust))
            table.setItem(i, 3, QTableWidgetItem(f"{o['total_amount']:.3f}"))
            table.setItem(i, 4, QTableWidgetItem(o["status"]))
        layout.addWidget(table)

        def show_details():
            row = table.currentRow()
            if row < 0:
                return
            self.show_invoice_details(orders[row]["id"])

        view_btn = QPushButton("عرض تفاصيل الفاتورة المحددة")
        view_btn.clicked.connect(show_details)
        layout.addWidget(view_btn)
        table.clicked.connect(lambda: show_details())

        dialog.exec()

    def show_invoice_details(self, order_id):
        order = get_order_with_items(order_id)
        if not order:
            return
        show_invoice(self, order)

    def _pick_debtor(self, total, name, phone):
        names = [r["name"] for r in debts.customers()]
        if name and name not in names:
            names.insert(0, name)
        elif not name:
            names.insert(0, "")
        choice, ok = QInputDialog.getItem(
            self, "بيع بالدين", f"المبلغ: {total:.3f}\nاختر الزبون أو اكتب اسم جديد:",
            names, names.index(name) if name in names else 0, True)
        choice = choice.strip()
        if not ok or not choice:
            return None
        debts.add_customer(choice, phone if choice == name else "")
        return next(dict(r) for r in debts.customers() if r["name"] == choice)

    def checkout(self, payment_method):
        if not self.cart:
            QMessageBox.warning(self, "تنبيه", "السلة فاضية")
            return

        subtotal, tax, total = self.update_totals()

        amount_tendered = total
        if payment_method == "كاش":
            amount_tendered, ok = get_double_input(
                self, "المبلغ المستلم من الزبون",
                f"الإجمالي المطلوب: {total:.3f}\nقديش عطاك الزبون؟",
                total, 0, 100000, 3
            )
            if not ok:
                return
            if amount_tendered < total:
                QMessageBox.warning(
                    self, "تنبيه",
                    f"المبلغ المستلم ({amount_tendered:.3f}) أقل من الإجمالي ({total:.3f})"
                )
                return

        cash_paid = total if payment_method == "كاش" else 0
        card_paid = total if payment_method == "شبكة" else 0

        name, phone = self.customer_name_input.text(), self.customer_phone_input.text()
        debtor = None
        if payment_method == "دين":
            debtor = self._pick_debtor(total, name.strip(), phone.strip())
            if not debtor:
                return
            name, phone = debtor["name"], debtor["phone"]
        customer_id = get_or_create_customer(name, phone)

        try:
            order_id, order_number, total_amount, change_due = create_order(
                shift_id=self.current_shift_id,
                user_id=self.current_user["id"],
                items=self.cart,
                discount_amount=self.discount_amount,
                payment_method=payment_method,
                cash_paid=cash_paid,
                card_paid=card_paid,
                customer_id=customer_id,
                amount_tendered=amount_tendered,
                debt_customer_id=debtor["id"] if debtor else None,
            )
        except InsufficientStockError as e:
            QMessageBox.warning(self, "المخزون", str(e))
            return
        except Exception as e:
            logging.getLogger(__name__).exception("فشل حفظ الفاتورة")
            QMessageBox.critical(self, "خطأ", f"الفاتورة ما انحفظت، والسلة زي ما هي. جرّب مرة ثانية.\n{e}")
            return

        summary = (
            f"تم إتمام الفاتورة رقم {order_number}\n"
            f"الإجمالي: {total_amount:.3f}"
        )
        if payment_method == "كاش":
            summary += f"\nالمبلغ المستلم: {amount_tendered:.3f}"
            summary += f"\nالباقي للزبون: {change_due:.3f}"

        if debtor:
            balance = next(r["fils"] for r in debts.customers() if r["id"] == debtor["id"])
            summary += f"\nانسجلت دين على {debtor['name']}، رصيده: {balance / 1000:.3f}"
        QMessageBox.information(self, "تمت العملية", summary)
        self._last_order_id = order_id

        if payment_method == "كاش":
            open_cash_drawer(
                printer_port=get_setting("printer_port", "") or None,
                printer_name=get_setting("printer_name", "") or None,
            )

        order_data = get_order_with_items(order_id)
        if order_data:
            store_name = get_setting("store_name", DISPLAY_NAME)
            footer = get_setting("receipt_footer", "شكراً لزيارتكم")
            success, msg = print_receipt(
                order_data, store_name=store_name,
                tax_percent=float(get_setting("tax_percent", "16")), footer=footer,
                printer_port=get_setting("printer_port", "") or None,
                printer_name=get_setting("printer_name", "") or None,
            )
            if not success:
                QMessageBox.warning(self, "تنبيه طباعة", msg)

        self.cart = []
        self.discount_amount = 0
        self.customer_name_input.clear()
        self.customer_phone_input.clear()
        self._dlg_name.clear()
        self._dlg_phone.clear()
        self.refresh_cart_table()
        self.refresh_today_stats()
        self.focus_barcode_input()
