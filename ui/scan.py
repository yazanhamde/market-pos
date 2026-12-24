import time

from PySide6.QtWidgets import QApplication, QLineEdit, QAbstractSpinBox
from PySide6.QtCore import QObject, QEvent, Qt


class ScanCatcher(QObject):
    def __init__(self, owner, on_code):
        super().__init__(owner)
        self.owner, self.on_code = owner, on_code
        self.buffer, self.last, self.restore = "", 0.0, None
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() != QEvent.Type.KeyPress or not self.owner.isVisible():
            return False
        modal = QApplication.activeModalWidget()
        if QApplication.activePopupWidget() or (modal is not None and modal is not self.owner):
            return False
        focus = QApplication.focusWidget()
        if obj is not (focus or self.owner.window()):
            return False
        now = time.monotonic()
        fast = now - self.last < 0.08

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            code, self.buffer = self.buffer, ""
            if not (fast and len(code) >= 4):
                return False
            if self.restore:
                self.restore()
            self.on_code(code)
            return True

        char = event.text()
        if not char.strip() or not char.isprintable():
            return False
        if not fast or not self.buffer:
            self.buffer, self.restore = "", None
            if isinstance(focus, QLineEdit):
                self.restore = lambda w=focus, v=focus.text(): w.setText(v)
            elif isinstance(focus, QAbstractSpinBox):
                self.restore = lambda w=focus, v=focus.value(): w.setValue(v)
        self.buffer += char
        self.last = now
        return not isinstance(focus, (QLineEdit, QAbstractSpinBox))
