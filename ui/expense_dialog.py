from PySide6.QtWidgets import (QDialog, QFormLayout, QLineEdit, QDoubleSpinBox, QCheckBox,
                               QDialogButtonBox, QMessageBox)
from PySide6.QtCore import Qt

from database.data_access import add_expense
from database.extra_reports import open_shift_id


class ExpenseDialog(QDialog):

    def __init__(self, user, shift_id=None, parent=None):
        super().__init__(parent)
        self.user, self.shift_id = user, shift_id
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("تسجيل مصروف")
        self.setMinimumWidth(420)
        form = QFormLayout(self)
        self.desc = QLineEdit()
        self.desc.setPlaceholderText("كهربا، أكياس...")
        form.addRow("الوصف:", self.desc)
        self.amount = QDoubleSpinBox()
        self.amount.setDecimals(3)
        self.amount.setRange(0, 1_000_000)
        self.amount.setMinimumHeight(40)
        form.addRow("المبلغ:", self.amount)
        self.from_drawer = None
        if shift_id is None:
            self.from_drawer = QCheckBox("من درج الشِفت المفتوح")
            self.from_drawer.setChecked(bool(open_shift_id()))
            form.addRow(self.from_drawer)
        buttons = QDialogButtonBox()
        buttons.addButton("حفظ", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("إلغاء", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def accept(self):
        desc, amount = self.desc.text().strip(), self.amount.value()
        if not desc or amount <= 0:
            QMessageBox.warning(self, "تنبيه", "اكتب وصف ومبلغ أكبر من صفر")
            return
        shift_id = self.shift_id
        if self.from_drawer and self.from_drawer.isChecked():
            shift_id = open_shift_id()
            if not shift_id:
                QMessageBox.warning(self, "تنبيه", "ما في شِفت مفتوح. شيل علامة الدرج")
                return
        add_expense(shift_id, desc, amount, self.user["id"])
        super().accept()
        QMessageBox.information(self.parent(), "المصاريف", f"تسجل المصروف: {desc} ({amount:.3f})")
