from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem,
                               QHeaderView, QInputDialog, QMessageBox, QAbstractItemView)
from PySide6.QtCore import Qt

from database import debts


def _button(text, action, name=""):
    b = QPushButton(text)
    b.setObjectName(name)
    b.setAutoDefault(False)
    b.setMinimumHeight(40)
    b.clicked.connect(action)
    return b


class DebtsDialog(QDialog):
    def __init__(self, shift_id, parent=None):
        super().__init__(parent)
        self.shift_id = shift_id
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("دفتر الديون")
        self.resize(900, 540)

        root = QVBoxLayout(self)
        self.total_label = QLabel()
        self.total_label.setObjectName("titleLabel")
        root.addWidget(self.total_label)
        body = QHBoxLayout()
        root.addLayout(body)

        side = QVBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("ابحث بالاسم أو الهاتف...")
        self.search.textChanged.connect(lambda _: self.reload())
        self.list = QListWidget()
        self.list.setFixedWidth(280)
        self.list.currentItemChanged.connect(lambda *_: self.show_customer())
        side.addWidget(self.search)
        side.addWidget(self.list)
        side.addWidget(_button("زبون جديد", self.new_customer))
        body.addLayout(side)

        main = QVBoxLayout()
        self.balance_label = QLabel()
        self.balance_label.setObjectName("totalLabel")
        main.addWidget(self.balance_label)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["التاريخ", "الحركة", "المبلغ", "ملاحظة"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 150)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        main.addWidget(self.table)
        actions = QHBoxLayout()
        self.actions = [_button("تسجيل دين", lambda: self.record(1), "dangerBtn"),
                        _button("تسجيل دفعة", lambda: self.record(-1), "successBtn"),
                        _button("حذف آخر حركة", self.undo, "secondaryBtn")]
        if shift_id is not None:
            self.actions.pop().deleteLater()
        for b in self.actions:
            actions.addWidget(b)
        main.addLayout(actions)
        body.addLayout(main, stretch=1)
        self.reload()

    def current(self):
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def reload(self, select=None):
        select = select or (self.current() or {}).get("id")
        text = self.search.text().strip()
        rows = [dict(r) for r in debts.customers()]
        self.total_label.setText(f"مجموع الديون: {sum(r['fils'] for r in rows) / 1000:.3f}")
        self.list.clear()
        for r in rows:
            if text in r["name"] or text in (r["phone"] or ""):
                item = QListWidgetItem(f"{r['name']}   •   {r['fils'] / 1000:.3f}")
                item.setData(Qt.ItemDataRole.UserRole, r)
                self.list.addItem(item)
                if r["id"] == select:
                    self.list.setCurrentItem(item)
        self.show_customer()

    def show_customer(self):
        c = self.current()
        for b in self.actions:
            b.setVisible(bool(c))
        self.balance_label.setText(f"{c['name']}: {'عليه' if c['fils'] >= 0 else 'إله'} {abs(c['fils']) / 1000:.3f}" if c
                                   else "اختر زبون أو أضف زبون جديد")
        rows = debts.entries(c["id"]) if c else []
        self.table.setRowCount(len(rows))
        for i, e in enumerate(rows):
            values = (e["created_at"], "دين" if e["fils"] > 0 else "دفعة",
                      f"{abs(e['fils']) / 1000:.3f}", e["note"])
            for col, value in enumerate(values):
                self.table.setItem(i, col, QTableWidgetItem(value))

    def new_customer(self):
        name, ok = QInputDialog.getText(self, "زبون جديد", "اسم الزبون:")
        name = name.strip()
        if not ok or not name:
            return
        phone, _ = QInputDialog.getText(self, "زبون جديد", "رقم الهاتف (اختياري):")
        debts.add_customer(name, phone.strip())
        self.search.clear()
        self.reload(select=next(r["id"] for r in debts.customers() if r["name"] == name))

    def record(self, sign):
        c = self.current()
        if not c:
            return
        title = "تسجيل دين" if sign > 0 else "تسجيل دفعة"
        maximum = 100000.0 if sign > 0 else c["fils"] / 1000
        if maximum <= 0:
            QMessageBox.information(self, title, "ما على هاد الزبون دين.")
            return
        amount, ok = QInputDialog.getDouble(self, title, "المبلغ:", 0, 0, maximum, 3)
        if not ok or amount <= 0:
            return
        cash_shift_id = None
        if sign < 0:
            methods, label = ["كاش", "شبكة"], "طريقة الدفع:"
            if self.shift_id is None:
                methods, label = ["شبكة"], "طريقة الدفع (الكاش بيتسجل من عند الكاشير):"
            method, ok = QInputDialog.getItem(self, title, label, methods, 0, False)
            if not ok:
                return
            if method == "كاش":
                cash_shift_id = self.shift_id
        note, ok = QInputDialog.getText(self, title, "ملاحظة (اختياري):")
        if ok:
            note = note.strip()
            if sign < 0:
                note = f"{method} - {note}" if note else method
            debts.add_entry(c["id"], sign * amount, note, cash_shift_id)
            self.reload()

    def undo(self):
        c = self.current()
        rows = debts.entries(c["id"]) if c else []
        if rows and rows[0]["order_id"]:
            QMessageBox.information(self, "حذف", "هاي حركة فاتورة، بتنشطب من شاشة المرتجع.")
        elif rows and rows[0]["cash_shift_id"] and not debts.shift_is_open(rows[0]["cash_shift_id"]):
            QMessageBox.information(self, "حذف", "هاي دفعة كاش محسوبة على شِفت سابق، ما بتنحذف.")
        elif rows and QMessageBox.question(
                self, "حذف", f"حذف آخر حركة بمبلغ {abs(rows[0]['fils']) / 1000:.3f}؟"
        ) == QMessageBox.StandardButton.Yes:
            debts.delete_entry(rows[0]["id"])
            self.reload()
