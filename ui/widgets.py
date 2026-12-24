from PySide6.QtWidgets import (QDoubleSpinBox, QDialog, QVBoxLayout, QLabel,
                              QDialogButtonBox)
from PySide6.QtCore import Qt


class SmartDoubleSpinBox(QDoubleSpinBox):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setButtonSymbols(QDoubleSpinBox.UpDownArrows)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def keyPressEvent(self, event):
        if event.text() == ",":
            self.lineEdit().insert(".")
            return
        super().keyPressEvent(event)

    def validate(self, text, pos):
        fixed = text.replace(",", ".")
        return super().validate(fixed, pos)

    def valueFromText(self, text):
        return super().valueFromText(text.replace(",", "."))


class AmountInputDialog(QDialog):

    def __init__(self, parent=None, title="إدخال قيمة", label="القيمة:",
                 value=0, min_value=0, max_value=1000000, decimals=3, suffix=""):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle(title)
        self.setMinimumWidth(320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(14)

        lbl = QLabel(label)
        lbl.setObjectName("dialogLabel")
        layout.addWidget(lbl)

        self.spin = SmartDoubleSpinBox()
        self.spin.setRange(min_value, max_value)
        self.spin.setDecimals(decimals)
        self.spin.setValue(value)
        if suffix:
            self.spin.setSuffix(suffix)
        self.spin.setObjectName("bigNumberInput")
        self.spin.selectAll()
        layout.addWidget(self.spin)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("تأكيد")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.spin.setFocus()

    def value(self):
        return self.spin.value()


def get_double_input(parent, title, label, value=0, min_value=0, max_value=1000000,
                      decimals=3, suffix=""):
    dialog = AmountInputDialog(parent, title, label, value, min_value, max_value, decimals, suffix)
    ok = dialog.exec() == QDialog.DialogCode.Accepted
    return dialog.value(), ok
