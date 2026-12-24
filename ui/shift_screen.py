from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton, QFrame, QMessageBox, QLineEdit)
from utils.app_info import DISPLAY_NAME
from PySide6.QtCore import Qt

from ui.widgets import SmartDoubleSpinBox
from ui.close_result_dialog import CloseResultDialog

from database.data_access import open_shift, close_shift, get_shift_summary, get_shift_item_summary, get_setting, get_shift_detail
from utils.printer import print_raw_text
from utils.backup import backup_now


class OpenShiftScreen(QWidget):

    def __init__(self, current_user, on_shift_opened):
        super().__init__()
        self.current_user = current_user
        self.on_shift_opened = on_shift_opened
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.init_ui()

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(360)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(14)

        title = QLabel("بداية الشِفت")
        title.setObjectName("titleLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        cashier_header = QLabel("الماسك:")
        cashier_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cashier_header.setStyleSheet("font-size: 13px; color: #2c7be5; padding: 2px 0;")
        layout.addWidget(cashier_header)

        self.cashier_name_input = QLineEdit()
        self.cashier_name_input.setText(self.current_user["full_name"])
        self.cashier_name_input.setReadOnly(True)
        self.cashier_name_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.cashier_name_input.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(self.cashier_name_input)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(sep)

        layout.addWidget(QLabel("الرصد الافتتاحي بالدرج (كاش):"))
        self.opening_cash_input = SmartDoubleSpinBox()
        self.opening_cash_input.setRange(0, 100000)
        self.opening_cash_input.setDecimals(3)
        layout.addWidget(self.opening_cash_input)

        start_btn = QPushButton("بدء الشِفت")
        start_btn.setObjectName("successBtn")
        start_btn.clicked.connect(self.start_shift)
        layout.addWidget(start_btn)

        outer.addWidget(card, alignment=Qt.AlignmentFlag.AlignCenter)

    def start_shift(self):
        cashier_name = self.cashier_name_input.text().strip()
        if not cashier_name:
            QMessageBox.warning(self, "تنبيه", "الرجاء إدخال اسم الموظف قبل بدء الشِفت")
            self.cashier_name_input.setFocus()
            return
        opening_cash = self.opening_cash_input.value()
        shift_id = open_shift(self.current_user["id"], opening_cash, cashier_name)
        self.on_shift_opened(shift_id)


class CloseShiftScreen(QWidget):

    def __init__(self, current_user, shift_id, on_shift_closed):
        super().__init__()
        self.current_user = current_user
        self.shift_id = shift_id
        self.on_shift_closed = on_shift_closed
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.init_ui()

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(400)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(14)

        title = QLabel("إقفال الشِفت")
        title.setObjectName("titleLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        summary = get_shift_summary(self.shift_id)
        cash_total = sum(o["cash_paid"] for o in summary["orders"])
        network_total = sum(o["card_paid"] for o in summary["orders"])
        layout.addWidget(QLabel(f"عدد الفواتير: {summary['orders_count']}"))
        layout.addWidget(QLabel(f"إجمالي المبيعات: {summary['total_sales']:.3f}"))
        layout.addWidget(QLabel(f"منها كاش: {cash_total:.3f}  |  شبكة: {network_total:.3f}"))

        detail = get_shift_detail(self.shift_id)
        layout.addWidget(QLabel(f"تسديد ديون (كاش): {detail['debt_cash']:.3f}"))
        layout.addWidget(QLabel(f"دفعات موردين من الدرج: {detail['supplier_cash']:.3f}"))
        layout.addWidget(QLabel(f"مرتجعات فواتير سابقة (كاش): {detail['refund_cash']:.3f}"))

        layout.addWidget(QLabel("الكاش الفعلي بالدرج الآن:"))
        self.actual_cash_input = SmartDoubleSpinBox()
        self.actual_cash_input.setRange(0, 100000)
        self.actual_cash_input.setDecimals(3)
        layout.addWidget(self.actual_cash_input)

        close_btn = QPushButton("تأكيد الإقفال")
        close_btn.setObjectName("dangerBtn")
        close_btn.clicked.connect(self.do_close)
        layout.addWidget(close_btn)

        outer.addWidget(card, alignment=Qt.AlignmentFlag.AlignCenter)

    def do_close(self):
        actual = self.actual_cash_input.value()
        result = close_shift(self.shift_id, actual, self.current_user["id"])

        ok, error = backup_now()
        if not ok:
            QMessageBox.warning(self, "النسخ الاحتياطي",
                                f"تسكّر الشِفت، بس {error}\nبلّغ المدير.")

        self.print_shift_report(result)

        CloseResultDialog(result, self).exec()
        self.on_shift_closed()

    def print_shift_report(self, close_result):
        summary = get_shift_summary(self.shift_id)
        items = get_shift_item_summary(self.shift_id)
        store_name = get_setting("store_name", DISPLAY_NAME)

        lines = []
        lines.append(f"=== {store_name} ===")
        lines.append("تقرير إقفال شِفت")
        shift_detail = get_shift_detail(self.shift_id)
        shift_cashier = (shift_detail['shift'].get('cashier_name') or self.current_user['full_name']) if shift_detail else self.current_user['full_name']
        lines.append(f"الكاشير: {shift_cashier}")
        lines.append("-" * 32)
        lines.append(f"عدد الفواتير: {summary['orders_count']}")
        lines.append(f"إجمالي المبيعات: {summary['total_sales']:.3f}")
        lines.append(f"تسديد ديون (كاش): {close_result['debt_cash']:.3f}")
        lines.append(f"مصاريف من الدرج: {close_result['expenses_total']:.3f}")
        lines.append(f"دفعات موردين من الدرج: {close_result['supplier_cash']:.3f}")
        lines.append(f"مرتجعات فواتير سابقة: {close_result['refund_cash']:.3f}")
        lines.append(f"الكاش المتوقع: {close_result['expected']:.3f}")
        lines.append(f"الكاش الفعلي: {close_result['actual']:.3f}")
        lines.append(f"الفرق (كاش فقط): {close_result['difference']:.3f}")
        lines.append("-" * 32)
        lines.append(f"إجمالي مدفوعات الشبكة: {close_result.get('network_total', 0):.3f}")
        lines.append("(بدون حساب فرق - عرض/تسجيل فقط)")
        lines.append("-" * 32)
        lines.append("إجمالي المبيعات حسب الصنف:")
        if items:
            for it in items:
                lines.append(f"{it['product_name_snapshot']} x{it['total_qty']}  ({it['total_amount']:.3f})")
        else:
            lines.append("(لا يوجد مبيعات هالشِفت)")
        lines.append("-" * 32)

        report_text = "\n".join(lines)
        success, print_msg = print_raw_text(
            report_text,
            printer_port=get_setting("printer_port", "") or None,
            printer_name=get_setting("printer_name", "") or None,
        )
        if not success:
            QMessageBox.warning(self, "تنبيه طباعة", f"ما قدرنا نطبع تقرير الإقفال: {print_msg}")
