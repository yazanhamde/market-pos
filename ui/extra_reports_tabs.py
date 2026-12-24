from datetime import timedelta
from PySide6.QtCore import QDate
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDateEdit,
                               QSpinBox, QLineEdit, QDoubleSpinBox, QTableWidget, QTableWidgetItem,
                               QHeaderView, QFileDialog, QMessageBox,
                               QCheckBox)
from database import extra_reports as q
from database.data_access import get_returned_orders_report, add_expense
from utils.excel_export import export_rows_to_excel
from utils.time_utils import jordan_today


class ReportTab(QWidget):
    def __init__(self, title, headers, fetch, dates=True, number=None, total_col=None):
        super().__init__()
        self.title, self.headers, self.fetch, self.total_col = title, headers, fetch, total_col
        self.rows, self.start, self.end, self.number = [], None, None, None
        self.box = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.box.addLayout(bar)
        if dates:
            today = jordan_today()
            self.start = self._date(bar, "من:", today.replace(day=1))
            self.end = self._date(bar, "إلى:", today)
        if number:
            bar.addWidget(QLabel(number[0]))
            self.number = QSpinBox()
            self.number.setRange(0, 999)
            self.number.setValue(number[1])
            bar.addWidget(self.number)
        for text, slot in (("عرض التقرير", self.load), ("تصدير Excel", self.export)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            bar.addWidget(button)
        bar.addStretch()
        self.total = QLabel()
        self.box.addWidget(self.total)
        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.box.addWidget(self.table)

    def _date(self, bar, label, value):
        edit = QDateEdit(QDate(value.year, value.month, value.day))
        edit.setCalendarPopup(True)
        edit.setDisplayFormat("yyyy/MM/dd")
        bar.addWidget(QLabel(label))
        bar.addWidget(edit)
        return edit

    def load(self):
        args = [d.date().toString("yyyy-MM-dd") for d in (self.start, self.end) if d]
        if self.number:
            args.append(self.number.value())
        self.rows = self.fetch(*args)
        self.table.setRowCount(len(self.rows))
        for r, row in enumerate(self.rows):
            for c, value in enumerate(row[:len(self.headers)]):
                self.table.setItem(r, c, QTableWidgetItem(_show(self.headers[c], value)))
        text = f"عدد السطور: {len(self.rows)}"
        if self.total_col is not None:
            text += f"    |    مجموع {self.headers[self.total_col]}: " \
                    f"{sum(row[self.total_col] or 0 for row in self.rows):.3f}"
        self.total.setText(text)

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "حفظ التقرير", f"{self.title}.xlsx", "Excel (*.xlsx)")
        if path:
            self.load()
            ok, message = export_rows_to_excel(path, self.title, self.headers,
                                               [r[:len(self.headers)] for r in self.rows])
            (QMessageBox.information if ok else QMessageBox.warning)(self, "تصدير", message)


class ExpensesTab(ReportTab):
    def __init__(self, user):
        super().__init__("المصاريف", ["التاريخ", "الوصف", "المبلغ", "الموظف"],
                         lambda a, b: [r[1:] + r[:1] for r in q.expenses(a, b)], total_col=2)
        self.user = user
        bar = QHBoxLayout()
        self.desc = QLineEdit()
        self.desc.setPlaceholderText("وصف المصروف (كهربا، أكياس...)")
        self.amount = QDoubleSpinBox()
        self.amount.setDecimals(3)
        self.amount.setRange(0, 1_000_000)
        bar.addWidget(self.desc)
        bar.addWidget(self.amount)
        self.from_drawer = QCheckBox("من درج الشِفت المفتوح")
        self.from_drawer.setChecked(True)
        bar.addWidget(self.from_drawer)
        for text, slot in (("إضافة مصروف", self.add), ("حذف المحدد", self.remove)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            bar.addWidget(button)
        self.box.insertLayout(0, bar)

    def add(self):
        desc, amount = self.desc.text().strip(), self.amount.value()
        if not desc or amount <= 0:
            QMessageBox.warning(self, "تنبيه", "اكتب وصف ومبلغ أكبر من صفر")
            return
        shift_id = q.open_shift_id() if self.from_drawer.isChecked() else None
        if self.from_drawer.isChecked() and not shift_id:
            QMessageBox.warning(self, "تنبيه", "ما في شِفت مفتوح. افتح شِفت أو شيل علامة الدرج")
            return
        add_expense(shift_id, desc, amount, self.user["id"])
        self.desc.clear()
        self.amount.setValue(0)
        self.load()

    def remove(self):
        row = self.table.currentRow()
        if row >= 0 and QMessageBox.question(self, "تأكيد", "حذف المصروف المحدد؟") == QMessageBox.StandardButton.Yes:
            if q.shift_closed("expenses", "shift_id", self.rows[row][-1]):
                QMessageBox.warning(self, "تنبيه", "هالمصروف من شِفت مقفول، ما بينحذف")
                return
            q.delete_expense(self.rows[row][-1])
            self.load()


def _show(header, value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:g}" if header == "الكمية" else f"{value:.3f}"
    return str(value)


def _returns(a, b):
    return [(r["order_number"], r["returned_at"], r["total_amount"], r["cashier_name"],
             r["returned_by_name"], r["return_reason"]) for r in get_returned_orders_report(a, b)]


def build_tabs(user):
    return [
        (ExpensesTab(user), "المصاريف"),
        (ReportTab("المرتجعات", ["الفاتورة", "وقت الإرجاع", "المبلغ", "الكاشير", "مين رجّع", "السبب"],
                   _returns, total_col=2), "المرتجعات"),
        (ReportTab("الديون", ["الزبون", "الهاتف", "الرصيد", "اندان بالفترة", "سدّد بالفترة", "آخر دفعة"],
                   q.debt_summary, total_col=2), "الديون"),
        (ReportTab("طرق الدفع", ["اليوم", "الفواتير", "كاش", "شبكة", "دين", "المجموع"],
                   q.payment_methods, total_col=5), "طرق الدفع"),
        (ReportTab("البضاعة الراكدة", ["الفئة", "المنتج", "الكمية", "آخر بيع"],
                   lambda days: q.dead_stock(str(jordan_today() - timedelta(days=days))), dates=False,
                   number=("ما انباع من كم يوم:", 30)), "الراكدة"),
        (ReportTab("سجل العمليات", ["الوقت", "الموظف", "العملية", "التفاصيل"], q.audit), "السجل"),
    ]
