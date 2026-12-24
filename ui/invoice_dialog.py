from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

MUTED = "color: #8A94A6; font-size: 13px;"


def _label(text, style="font-size: 15px;"):
    label = QLabel(str(text))
    label.setStyleSheet(style)
    return label


def build_invoice(parent, order):
    dialog = QDialog(parent)
    dialog.setWindowTitle("تفاصيل الفاتورة")
    dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    dialog.setMinimumSize(520, 560)
    root = QVBoxLayout(dialog)
    root.setContentsMargins(20, 18, 20, 18)
    root.setSpacing(14)

    status = order.get("status") or ""
    color = "#DC2626" if status in ("مرتجعة", "ملغاة") else "#16A34A"
    head = QHBoxLayout()
    head.addWidget(_label("\u2066" + order["order_number"] + "\u2069",
                          "font-size: 19px; font-weight: 800;"))
    head.addStretch()
    if status:
        head.addWidget(_label(status, f"background: {color}; color: white; border-radius: 11px;"
                                      " padding: 3px 12px; font-weight: 700;"))
    root.addLayout(head)

    if status in ("مرتجعة", "ملغاة"):
        note = _label(f"السبب: {order.get('reason') or '-'}  |  بواسطة: {order.get('actor_name') or '-'}")
        note.setWordWrap(True)
        root.addWidget(note)

    info = QGridLayout()
    created = str(order.get("created_at") or "")[:16]
    for col, (title, value) in enumerate((("الوقت", "\u2066" + created + "\u2069"),
                                          ("الكاشير", order.get("cashier_name") or "-"),
                                          ("طريقة الدفع", order.get("payment_method") or "-"))):
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute
        for row, (text, style) in enumerate(((title, MUTED), (value, "font-size: 15px; font-weight: 700;"))):
            label = _label(text, style)
            label.setAlignment(right | Qt.AlignmentFlag.AlignVCenter)
            info.addWidget(label, row, col)
        info.setColumnStretch(col, 1)
    root.addLayout(info)

    items = order.get("items", [])
    table = QTableWidget(len(items), 4)
    table.setHorizontalHeaderLabels(["الصنف", "الكمية", "السعر", "الإجمالي"])
    table.verticalHeader().hide()
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    for row, it in enumerate(items):
        name = it["product_name_snapshot"]
        if it.get("options_snapshot"):
            name += f" ({it['options_snapshot']})"
        qty = it["quantity"]
        price = it.get("unit_price", it["line_total"] / qty if qty else 0)
        for col, text in enumerate((name, f"{qty:g}", f"{price:.3f}", f"{it['line_total']:.3f}")):
            cell = QTableWidgetItem(text)
            if col:
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(row, col, cell)
    root.addWidget(table, stretch=1)

    card = QFrame()
    card.setObjectName("card")
    totals = QGridLayout(card)
    for row, (title, key) in enumerate((("المجموع الفرعي", "subtotal"), ("الخصم", "discount_amount"),
                                        ("الضريبة", "tax_amount"), ("الإجمالي", "total_amount"))):
        big = "font-size: 24px; font-weight: 800;" if key == "total_amount" else "font-size: 15px;"
        totals.addWidget(_label(title, big), row, 0)
        totals.addWidget(_label(f"{order.get(key) or 0:.3f}", big), row, 1,
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute)
    root.addWidget(card)

    close = QPushButton("إغلاق")
    close.setObjectName("navBtn")
    close.setMinimumHeight(40)
    close.clicked.connect(dialog.accept)
    root.addWidget(close)
    return dialog


def show_invoice(parent, order):
    build_invoice(parent, order).exec()
