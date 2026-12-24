from PySide6.QtWidgets import QWidget, QGridLayout, QVBoxLayout, QLabel, QPushButton, QAbstractSpinBox
from PySide6.QtCore import Qt, QEvent


class CalcPad(QWidget):
    def __init__(self, fields):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        screens = QGridLayout()
        root.addLayout(screens)
        self.spins = [spin for _, spin in fields]
        for i, (caption, spin) in enumerate(fields):
            spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            spin.setStyleSheet("font-size: 26px; font-weight: 700; min-height: 30px;")
            spin.installEventFilter(self)
            spin.setProperty("noTouchKeyboard", True)
            screens.addWidget(QLabel(caption), (i // 2) * 2, i % 2)
            screens.addWidget(spin, (i // 2) * 2 + 1, i % 2)
        self.active, self.buffer = self.spins[0], ""

        keys = QGridLayout()
        keys.setSpacing(6)
        keys.setContentsMargins(0, 0, 0, 0)
        pad = QWidget()
        pad.setObjectName("keys")
        pad.setStyleSheet("QWidget#keys { background: transparent; }")
        pad.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        pad.setLayout(keys)
        for i, key in enumerate(["7", "8", "9", "4", "5", "6", "1", "2", "3", ".", "0", "⌫", "C"]):
            button = QPushButton(key)
            button.setObjectName("dangerBtn" if key == "C" else "secondaryBtn")
            button.setStyleSheet("font-size: 24px; font-weight: 700; min-height: 22px; padding: 6px; border-radius: 12px;")
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, k=key: self.press(k))
            if key == "C":
                keys.addWidget(button, 0, 3, 4, 1)
                button.setStyleSheet(button.styleSheet() + "min-height: 150px;")
            else:
                keys.addWidget(button, i // 3, i % 3)
        root.addWidget(pad)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.FocusIn:
            self.active, self.buffer = obj, ""
        return False

    def press(self, key):
        spin = self.active
        if not spin.isEnabled():
            return
        if float(self.buffer or 0) != spin.value():
            self.buffer = ""
        text = self.buffer
        if key == "C":
            text = ""
        elif key == "⌫":
            text = text[:-1]
        elif key == ".":
            if spin.decimals() and "." not in text:
                text = (text or "0") + "."
        else:
            text += key
        if "." in text and len(text.split(".")[1]) > spin.decimals():
            return
        if float(text or 0) > spin.maximum():
            return
        self.buffer = text
        spin.setValue(float(text or 0))
