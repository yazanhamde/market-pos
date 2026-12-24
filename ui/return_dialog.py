from PySide6.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                              QScrollArea, QComboBox, QLineEdit, QDialog,
                              QListWidget,
                              QListWidgetItem)
from PySide6.QtCore import Qt
from database.data_access import (get_order_by_number, get_recent_orders)


class ReturnInvoiceDialog(QDialog):

    def __init__(self, shift_id=None, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("مرتجع")
        self.resize(760, 460)
        self.found_order = None
        self.shift_id = shift_id

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel("استرجاع فاتورة")
        title.setObjectName("titleLabel")
        layout.addWidget(title)

        self.order_number_input = QLineEdit()
        self.order_number_input.setPlaceholderText("ابحث برقم الفاتورة أو المبلغ")
        self.order_number_input.textChanged.connect(self._filter)
        self.order_number_input.returnPressed.connect(self.search_order)
        layout.addWidget(self.order_number_input)

        body = QHBoxLayout()
        self.recent_list = QListWidget()
        self.recent_list.setFixedWidth(290)
        self.recent_list.currentItemChanged.connect(self._on_select)
        body.addWidget(self.recent_list)

        self.details_label = QLabel()
        self.details_label.setWordWrap(True)
        self.details_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.details_label.setContentsMargins(14, 12, 14, 12)
        details = QScrollArea()
        details.setWidgetResizable(True)
        details.setWidget(self.details_label)
        body.addWidget(details, stretch=1)
        layout.addLayout(body, stretch=1)

        self.reason_input = QComboBox()
        self.reason_input.setEditable(True)
        self.reason_input.addItems(["", "طلب الزبون", "خطأ بالفاتورة", "منتج تالف", "منتهي الصلاحية"])
        self.reason_input.lineEdit().setPlaceholderText("سبب الاسترجاع (اختياري)")
        layout.addWidget(self.reason_input)

        buttons = QHBoxLayout()
        cancel = QPushButton("إغلاق")
        cancel.setObjectName("secondaryBtn")
        cancel.clicked.connect(self.reject)
        self.ok_button = QPushButton()
        self.ok_button.setObjectName("dangerBtn")
        self.ok_button.setStyleSheet("QPushButton:disabled { background: #8b94a8; }")
        self.ok_button.clicked.connect(self.handle_accept)
        for b in (cancel, self.ok_button):
            b.setAutoDefault(False)
            b.setMinimumHeight(44)
        buttons.addWidget(cancel)
        buttons.addWidget(self.ok_button, stretch=1)
        layout.addLayout(buttons)

        self._load_recent_orders()
        self._show(None)
        self.order_number_input.setFocus()

    def _load_recent_orders(self):
        orders = get_recent_orders(limit=30 if self.shift_id is None else 500, shift_id=self.shift_id)
        for o in orders:
            text = f"{o['total_amount']:.3f}   •   {o['created_at'][11:16]}\n{o['order_number']}"
            if o["status"] == "مرتجعة":
                text += "   (مسترجعة)"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, o["order_number"])
            self.recent_list.addItem(item)

    def _filter(self, text):
        self.recent_list.setCurrentRow(-1)
        self.recent_list.clearSelection()
        self._show(None)
        for i in range(self.recent_list.count()):
            item = self.recent_list.item(i)
            item.setHidden(text.strip().lower() not in item.text().lower())

    def _on_select(self, item, _previous=None):
        self._show(get_order_by_number(item.data(Qt.ItemDataRole.UserRole)) if item else None)

    def search_order(self):
        text = self.order_number_input.text().strip()
        if not text:
            return
        visible = [self.recent_list.item(i) for i in range(self.recent_list.count())
                   if not self.recent_list.item(i).isHidden()]
        order = get_order_by_number(text)
        if order and self.shift_id is not None and order["shift_id"] != self.shift_id:
            order = None
        if order:
            self._show(order)
        elif len(visible) == 1:
            self.recent_list.setCurrentItem(visible[0])
        elif not visible:
            self.details_label.setText("ما لقينا فاتورة بهاد الرقم.")

    def _show(self, order):
        self.found_order = None
        self.ok_button.setEnabled(False)
        self.ok_button.setText("استرجاع الفاتورة")
        if not order:
            self.details_label.setText("اختر فاتورة من القائمة لعرض تفاصيلها.")
            return
        lines = [f"فاتورة \u2066{order['order_number']}\u2069", f"{order.get('created_at', '')}", ""]
        lines += [f"{i['product_name_snapshot']}  × {i['quantity']}  =  {i['line_total']:.3f}"
                  for i in order["items"]]
        lines += ["", f"الإجمالي: {order['total_amount']:.3f}"]
        if order["status"] in ("مرتجعة", "ملغاة"):
            lines.append(f"لا يمكن استرجاعها، الفاتورة {order['status']}.")
        else:
            self.found_order = order
            self.ok_button.setEnabled(True)
            self.ok_button.setText(f"استرجاع {order['total_amount']:.3f}")
        self.details_label.setText("\n".join(lines))

    def handle_accept(self):
        if self.found_order:
            self.accept()

    def get_result(self):
        return self.found_order, self.reason_input.currentText().strip()
