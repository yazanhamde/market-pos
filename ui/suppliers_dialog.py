from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
                               QPushButton, QComboBox, QCheckBox, QListWidget, QListWidgetItem,
                               QMessageBox, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QTabWidget, QWidget, QTableWidget, QTableWidgetItem, QHeaderView,
                               QAbstractItemView)
from PySide6.QtCore import Qt

from database import suppliers
from database.extra_reports import open_shift_id


def _spin(value, maximum):
    box = QDoubleSpinBox()
    box.setRange(0, maximum)
    box.setDecimals(3)
    box.setValue(value)
    box.setMinimumHeight(40)
    return box


class MoneyDialog(QDialog):

    def __init__(self, name, balance=None, parent=None):
        super().__init__(parent)
        self.balance = balance
        invoice = balance is None
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle(f"{'فاتورة جديدة' if invoice else 'سداد ذمة'} - {name}")
        self.setMinimumWidth(430)
        form = QFormLayout(self)

        self.total = _spin(0, 1_000_000)
        self.paid = _spin(0, 0 if invoice else balance)
        if invoice:
            form.addRow("قيمة الفاتورة:", self.total)
        else:
            form.addRow(QLabel(f"الذمة الحالية: {balance:.3f}"))
        form.addRow("المدفوع هلأ:", self.paid)

        quick = QHBoxLayout()
        choices = [("المبلغ كامل", self.pay_full)]
        if invoice:
            choices.append(("كله ذمة", lambda: self.paid.setValue(0)))
        for text, action in choices:
            b = QPushButton(text)
            b.setObjectName("secondaryBtn")
            b.setAutoDefault(False)
            b.clicked.connect(action)
            quick.addWidget(b)
        form.addRow(quick)

        self.rest = QLabel()
        self.rest.setObjectName("totalLabel")
        form.addRow(self.rest)
        self.source = QComboBox()
        self.source.addItems(["من برّا الدرج", "من درج الشِفت المفتوح"])
        form.addRow("مصدر المصاري:", self.source)
        self.note = QLineEdit()
        self.note.setPlaceholderText("رقم الفاتورة أو ملاحظة (اختياري)")
        form.addRow("ملاحظة:", self.note)

        buttons = QDialogButtonBox()
        buttons.addButton("حفظ", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("إلغاء", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.total.valueChanged.connect(self.total_changed)
        self.paid.valueChanged.connect(lambda _: self.update_rest())
        self.update_rest()

    def total_changed(self, value):
        self.paid.setMaximum(value)
        self.update_rest()

    def pay_full(self):
        self.paid.setValue(self.paid.maximum())

    def update_rest(self):
        owed = self.total.value() if self.balance is None else self.balance
        label = "بيتسجل ذمة" if self.balance is None else "الباقي بعد الدفع"
        self.rest.setText(f"{label}: {owed - self.paid.value():.3f}")

    def accept(self):
        needed = self.total if self.balance is None else self.paid
        if needed.value() <= 0:
            QMessageBox.warning(self, "تنبيه", "اكتب مبلغ أكبر من صفر.")
        elif self.from_drawer() and self.paid.value() and not open_shift_id():
            QMessageBox.warning(self, "تنبيه", "ما في شِفت مفتوح. اختر «من برّا الدرج».")
        else:
            super().accept()

    def from_drawer(self):
        return self.source.currentIndex() == 1

    def shift_id(self):
        return open_shift_id() if self.from_drawer() else None


class SuppliersDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("الموردين والموزعين")
        self.resize(1000, 600)
        self.setStyleSheet("QCheckBox::indicator { border: 2px solid #7A859C; border-radius: 4px; }"
                           "QCheckBox::indicator:checked { background: #2563EB; border-color: #2563EB; }")
        root = QHBoxLayout(self)

        self.list = QListWidget()
        self.list.setFixedWidth(370)
        self.list.currentItemChanged.connect(lambda *_: self.fill())
        root.addWidget(self.list)

        side = QVBoxLayout()
        root.addLayout(side, stretch=1)
        self.total_label = QLabel()
        self.total_label.setObjectName("titleLabel")
        side.addWidget(self.total_label)
        self.tabs = QTabWidget()
        side.addWidget(self.tabs)
        info = QWidget()
        form = QVBoxLayout(info)
        self.name = QLineEdit()
        self.name.setPlaceholderText("الاسم")
        self.kind = QComboBox()
        self.kind.addItems(["مورد", "موزع"])
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("رقم الهاتف")
        self.note = QLineEdit()
        self.note.setPlaceholderText("ملاحظة (شو بيجيب مثلاً)")
        for widget in (self.name, self.kind, self.phone, self.note):
            form.addWidget(widget)

        form.addWidget(QLabel("أيام الزيارة (بتتكرر كل أسبوع):"))
        grid = QGridLayout()
        self.days = {}
        for i, (number, label) in enumerate(suppliers.DAYS):
            self.days[number] = QCheckBox(label)
            grid.addWidget(self.days[number], i // 4, i % 4)
        form.addLayout(grid)
        form.addStretch()

        def button(text, action, style=""):
            b = QPushButton(text)
            b.setObjectName(style)
            b.setAutoDefault(False)
            b.setMinimumHeight(40)
            b.clicked.connect(action)
            return b

        self.arrived_btn = button("وصل اليوم", self.arrived, "successBtn")
        form.addWidget(self.arrived_btn)
        row = QHBoxLayout()
        row.addWidget(button("حفظ", self.save))
        row.addWidget(button("جديد", self.new, "secondaryBtn"))
        self.delete_btn = button("حذف", self.delete, "dangerBtn")
        row.addWidget(self.delete_btn)
        form.addLayout(row)

        account = QWidget()
        box = QVBoxLayout(account)
        self.balance_label = QLabel()
        self.balance_label.setObjectName("totalLabel")
        box.addWidget(self.balance_label)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["التاريخ", "الحركة", "المبلغ", "ملاحظة"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(2, 90)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        box.addWidget(self.table)
        actions = QHBoxLayout()
        self.invoice_btn = button("فاتورة جديدة", self.invoice, "secondaryBtn")
        self.pay_btn = button("سداد ذمة", self.pay, "successBtn")
        self.undo_btn = button("حذف آخر حركة", self.undo, "secondaryBtn")
        for b in (self.invoice_btn, self.pay_btn, self.undo_btn):
            actions.addWidget(b)
        box.addLayout(actions)
        self.tabs.addTab(account, "الذمم والسداد")
        self.tabs.addTab(info, "المعلومات وأيام الزيارة")
        self.tabs.setCurrentIndex(1)
        self.reload()
        if self.list.count():
            self.list.setCurrentRow(0)
            self.tabs.setCurrentIndex(0)

    def current(self):
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def reload(self):
        selected = (self.current() or {}).get("id")
        due = {s["id"] for s in suppliers.due_today()}
        owed = suppliers.balances()
        self.total_label.setText(f"مجموع الذمم اللي عليك: {sum(owed.values()) / 1000:.3f}")
        self.list.clear()
        for s in sorted(suppliers.all_suppliers(), key=lambda s: s["id"] not in due):
            mark = "اليوم   " if s["id"] in due else ""
            debt = f"   •   ذمة {owed[s['id']] / 1000:.3f}" if owed.get(s["id"]) else ""
            item = QListWidgetItem(f"{mark}{s['name']} ({s['kind']}){debt}\n{suppliers.day_names(s['days'])}")
            item.setData(Qt.ItemDataRole.UserRole, s)
            self.list.addItem(item)
            if s["id"] == selected:
                self.list.setCurrentItem(item)
        self.fill()

    def fill(self):
        s = self.current() or {}
        self.name.setText(s.get("name", ""))
        self.kind.setCurrentText(s.get("kind", "مورد"))
        self.phone.setText(s.get("phone", ""))
        self.note.setText(s.get("note", ""))
        chosen = s.get("days", "").split(",")
        for number, box in self.days.items():
            box.setChecked(str(number) in chosen)
        self.delete_btn.setEnabled(bool(s))
        self.arrived_btn.setVisible(bool(s) and s["id"] in {d["id"] for d in suppliers.due_today()})

        self.show_account()

    def show_account(self):
        s = self.current()
        fils = suppliers.balances().get(s["id"], 0) if s else 0
        rows = suppliers.entries(s["id"]) if s else []
        self.balance_label.setText(f"{s['name']}: إله عليك {fils / 1000:.3f}" if s
                                   else "اختر مورد من القائمة أو أضف واحد جديد")
        self.invoice_btn.setEnabled(bool(s))
        self.pay_btn.setEnabled(fils > 0)
        self.undo_btn.setEnabled(bool(rows))
        self.table.setRowCount(len(rows))
        for i, e in enumerate(rows):
            kind = "فاتورة" if e["fils"] > 0 else "دفعة (درج)" if e["cash_shift_id"] else "دفعة"
            values = (e["created_at"], kind, f"{abs(e['fils']) / 1000:.3f}", e["note"])
            for col, value in enumerate(values):
                self.table.setItem(i, col, QTableWidgetItem(value))

    def _apply(self, action):
        try:
            action()
        except ValueError as error:
            QMessageBox.warning(self, "تنبيه", str(error))
        self.reload()

    def invoice(self):
        s = self.current()
        d = MoneyDialog(s["name"], parent=self)
        if d.exec():
            self._apply(lambda: suppliers.add_invoice(
                s["id"], d.total.value(), d.paid.value(), d.note.text().strip(), d.shift_id()))

    def pay(self):
        s = self.current()
        d = MoneyDialog(s["name"], suppliers.balances().get(s["id"], 0) / 1000, self)
        if d.exec():
            self._apply(lambda: suppliers.pay(
                s["id"], d.paid.value(), d.note.text().strip(), d.shift_id()))

    def undo(self):
        s = self.current()
        rows = suppliers.entries(s["id"]) if s else []
        if rows and QMessageBox.question(
                self, "حذف", f"حذف آخر حركة بمبلغ {abs(rows[0]['fils']) / 1000:.3f}؟"
        ) == QMessageBox.StandardButton.Yes:
            self._apply(lambda: suppliers.delete_last_entry(s["id"]))

    def new(self):
        self.tabs.setCurrentIndex(1)
        self.list.setCurrentRow(-1)
        self.list.clearSelection()
        self.fill()
        self.name.setFocus()

    def save(self):
        name = self.name.text().strip()
        days = [n for n, box in self.days.items() if box.isChecked()]
        if not name or not days:
            QMessageBox.warning(self, "تنبيه", "اكتب الاسم واختر يوم زيارة واحد على الأقل.")
            return
        s = self.current()
        suppliers.save(s["id"] if s else None, name, self.kind.currentText(),
                       self.phone.text().strip(), days, self.note.text().strip())
        self.reload()
        if not s:
            self.new()

    def arrived(self):
        if self.current():
            suppliers.mark_arrived(self.current()["id"])
            self.reload()

    def delete(self):
        s = self.current()
        if s and QMessageBox.question(self, "حذف", f"حذف {s['name']}؟") == QMessageBox.StandardButton.Yes:
            self._apply(lambda: suppliers.delete(s["id"]))
