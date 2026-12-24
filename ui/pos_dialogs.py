from PySide6.QtWidgets import (QVBoxLayout, QLabel, QFrame, QLineEdit, QDialog,
                              QRadioButton, QButtonGroup, QDialogButtonBox)
from PySide6.QtCore import Qt
from ui.widgets import SmartDoubleSpinBox


class VariantDialog(QDialog):

    def __init__(self, product, option_groups, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle(f"اختر: {product['name']}")
        self.product = product
        self.option_groups = option_groups
        self.group_widgets = {}

        layout = QVBoxLayout(self)
        title = QLabel(f"{product['name']} — اختر النوع/الخيار")
        title.setObjectName("titleLabel")
        layout.addWidget(title)

        for group in option_groups:
            box = QFrame()
            box.setObjectName("card")
            box_layout = QVBoxLayout(box)
            box_layout.addWidget(QLabel(f"{group['name']}:"))
            btn_group = QButtonGroup(self)
            widgets = {}
            for i, val in enumerate(group["values"]):
                extra = val["extra_price"]
                label = val["name"] if extra == 0 else f"{val['name']} (+{extra:.3f})"
                rb = QRadioButton(label)
                if i == 0:
                    rb.setChecked(True)
                btn_group.addButton(rb)
                box_layout.addWidget(rb)
                widgets[val["id"]] = rb
            self.group_widgets[group["id"]] = widgets
            layout.addWidget(box)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_selection(self):
        extra_total = 0
        parts = []
        for group in self.option_groups:
            widgets = self.group_widgets[group["id"]]
            for val in group["values"]:
                rb = widgets[val["id"]]
                if rb.isChecked():
                    extra_total += val["extra_price"]
                    parts.append(f"{group['name']}: {val['name']}")
        return extra_total, " | ".join(parts)


class QuickSaleDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("حاسبة البيع اليدوي / بدون باركود")
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("اسم الصنف (اختياري):"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("مثلاً: صنف متفرقة")
        layout.addWidget(self.name_input)

        layout.addWidget(QLabel("السعر:"))
        self.price_input = SmartDoubleSpinBox()
        self.price_input.setRange(0, 100000)
        self.price_input.setDecimals(3)
        self.price_input.setSingleStep(0.5)
        layout.addWidget(self.price_input)

        layout.addWidget(QLabel("الكمية:"))
        self.qty_input = SmartDoubleSpinBox()
        self.qty_input.setDecimals(0)
        self.qty_input.setRange(1, 999)
        self.qty_input.setValue(1)
        layout.addWidget(self.qty_input)

        layout.addWidget(QLabel("نسبة الضريبة % (اختياري):"))
        self.tax_input = SmartDoubleSpinBox()
        self.tax_input.setRange(0, 100)
        self.tax_input.setDecimals(2)
        self.tax_input.setValue(0)
        layout.addWidget(self.tax_input)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.price_input.setFocus()

    def get_values(self):
        name = self.name_input.text().strip() or "صنف يدوي"
        return name, self.price_input.value(), int(self.qty_input.value()), self.tax_input.value()
