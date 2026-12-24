from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
                               QLabel, QLineEdit, QPushButton, QWidget, QAbstractSpinBox,
                               QSpinBox, QDoubleSpinBox, QDateEdit, QCalendarWidget, QAbstractScrollArea, QAbstractItemView, QTableView, QScrollBar)
from PySide6.QtCore import Qt, QObject, QEvent, QTimer, QPoint

AR_ROWS = ["ضصثقفغعهخحجد", "شسيبلاتنمكط", "ئءؤرىةوزظذ", "أإآ،.-"]
EN_ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm", "@._-"]
SYM_ROWS = ["!@#$%^&*()", "-_=+[]{}", ";:'\"\\|/?", "<>.,~`"]
NUM_KEYS = ["7", "8", "9", "4", "5", "6", "1", "2", "3", ".", "0", "⌫"]


def _key(text, action, height=58, name="secondaryBtn"):
    button = QPushButton(text.replace("&", "&&"))
    button.setObjectName(name)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    button.setAutoDefault(False)
    button.setStyleSheet(f"font-size: 22px; font-weight: 700; min-height: {height}px; padding: 0 4px;")
    button.clicked.connect(lambda _=False: action())
    return button


class TouchKeyboard(QDialog):

    def __init__(self, parent, title, text="", numeric=False, password=False,
                 lang="ar", on_change=None, max_length=32767):
        super().__init__(parent)
        self.setWindowTitle("لوحة المفاتيح")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.numeric, self.lang, self.shift = numeric, lang, False
        self.on_change = on_change
        self.fresh = numeric

        root = QVBoxLayout(self)
        root.setSpacing(8)
        if title:
            caption = QLabel(title)
            caption.setWordWrap(True)
            caption.setStyleSheet("font-size: 18px; font-weight: 700;")
            root.addWidget(caption)

        top = QHBoxLayout()
        self.display = QLineEdit()
        self.display.setProperty("noTouchKeyboard", True)
        self.display.setMaxLength(max_length)
        self.display.setStyleSheet("font-size: 28px; font-weight: 700; min-height: 44px;")
        if password:
            self.display.setEchoMode(QLineEdit.EchoMode.Password)
        self.display.setText(text)
        self.display.textChanged.connect(self._changed)
        top.addWidget(self.display, 1)
        if password:
            top.addWidget(_key("إظهار", self._toggle_echo, 46))
        root.addLayout(top)

        self.keys_area = QVBoxLayout()
        root.addLayout(self.keys_area)
        self.keys_widget = None
        self._build_keys()

        bottom = QHBoxLayout()
        bottom.addWidget(_key("إلغاء", self.reject, 56, "dangerBtn"), 1)
        bottom.addWidget(_key("مسح الكل", self._clear, 56), 1)
        bottom.addWidget(_key("تم", self.accept, 56, "successBtn"), 2)
        root.addLayout(bottom)

    def text(self):
        return self.display.text()

    def _changed(self, text):
        if self.on_change:
            self.on_change(text)

    def _toggle_echo(self):
        hidden = self.display.echoMode() == QLineEdit.EchoMode.Password
        self.display.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)

    def _clear(self):
        self.fresh = False
        self.display.clear()

    def _type(self, char):
        if self.fresh:
            self.display.clear()
            self.fresh = False
        if self.numeric and char == "." and "." in self.display.text():
            return
        self.display.insert(char)

    def _backspace(self):
        self.fresh = False
        self.display.backspace()

    def _set_lang(self, lang):
        self.lang, self.shift = lang, False
        self._build_keys()

    def _toggle_shift(self):
        self.shift = not self.shift
        self._build_keys()

    def _build_keys(self):
        if self.keys_widget is not None:
            self.keys_widget.hide()
            self.keys_widget.deleteLater()
        self.keys_widget = QWidget()
        self.keys_widget.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.keys_area.addWidget(self.keys_widget)

        if self.numeric:
            grid = QGridLayout(self.keys_widget)
            for i, k in enumerate(NUM_KEYS):
                action = self._backspace if k == "⌫" else (lambda c=k: self._type(c))
                grid.addWidget(_key(k, action, 64), i // 3, i % 3)
            return

        column = QVBoxLayout(self.keys_widget)
        column.setContentsMargins(0, 0, 0, 0)
        rows = {"ar": AR_ROWS, "en": EN_ROWS, "sym": SYM_ROWS}[self.lang]
        for index, chars in enumerate(["1234567890"] + rows):
            row = QHBoxLayout()
            row.setSpacing(5)
            if index == 3 and self.lang == "en":
                row.addWidget(_key("⇧", self._toggle_shift))
            for char in chars:
                if self.lang == "en" and self.shift:
                    char = char.upper()
                row.addWidget(_key(char, lambda c=char: self._type(c)))
            if index == 0:
                row.addWidget(_key("⌫", self._backspace))
            column.addLayout(row)
        last = QHBoxLayout()
        for label, lang in (("عربي", "ar"), ("English", "en"), ("!#?", "sym")):
            last.addWidget(_key(label, lambda v=lang: self._set_lang(v),
                                name="successBtn" if lang == self.lang else "secondaryBtn"), 1)
        last.addWidget(_key("مسافة", lambda: self._type(" ")), 4)
        column.addLayout(last)

    def showEvent(self, event):
        super().showEvent(event)
        area = (self.parentWidget().screen() if self.parentWidget() else self.screen()).availableGeometry()
        self.resize(min(area.width(), 460 if self.numeric else 1100), self.sizeHint().height())
        self.move(area.x() + (area.width() - self.width()) // 2,
                  max(area.y(), area.bottom() - self.height() - 40))


def _caption_for(widget):
    edit = widget if isinstance(widget, QLineEdit) else None
    if edit and edit.placeholderText():
        return edit.placeholderText()
    window = widget.window()
    if window.inherits("QInputDialog"):
        return window.labelText()
    return ""


def _edit_text(edit):
    caption = _caption_for(edit)
    password = edit.echoMode() != QLineEdit.EchoMode.Normal
    numeric = "هاتف" in caption
    lang = "en" if password or "دخول" in caption or edit.property("kbLang") == "en" else "ar"
    original = edit.text()
    keyboard = TouchKeyboard(edit.window(), caption, original, numeric, password, lang,
                             on_change=edit.setText, max_length=edit.maxLength())
    keyboard.fresh = False
    accepted = keyboard.exec() == QDialog.DialogCode.Accepted
    keyboard.deleteLater()
    if not accepted:
        edit.setText(original)
    else:
        edit.returnPressed.emit()


def _edit_number(spin):
    decimals = spin.decimals() if isinstance(spin, QDoubleSpinBox) else 0
    keyboard = TouchKeyboard(spin.window(), _caption_for(spin), f"{spin.value():.{decimals}f}",
                             numeric=True)
    if keyboard.exec() == QDialog.DialogCode.Accepted:
        try:
            value = float(keyboard.text() or 0)
            spin.setValue(value if isinstance(spin, QDoubleSpinBox) else int(value))
        except ValueError:
            pass
    keyboard.deleteLater()


def _edit_date(edit):
    dialog = QDialog(edit.window())
    dialog.setWindowTitle("اختر التاريخ")
    dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    layout = QVBoxLayout(dialog)
    calendar = QCalendarWidget()
    calendar.setMinimumSize(620, 440)
    calendar.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
    calendar.setDateRange(edit.minimumDate(), edit.maximumDate())
    calendar.setSelectedDate(edit.date())
    layout.addWidget(calendar)
    row = QHBoxLayout()
    row.addWidget(_key("إلغاء", dialog.reject, 52, "dangerBtn"), 1)
    row.addWidget(_key("تم", dialog.accept, 52, "successBtn"), 2)
    layout.addLayout(row)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        edit.setDate(calendar.selectedDate())
    dialog.deleteLater()


def _input_target(widget):
    parent = widget.parentWidget()
    target = parent if isinstance(widget, QLineEdit) and isinstance(parent, QAbstractSpinBox) else widget
    if not isinstance(target, (QLineEdit, QAbstractSpinBox)):
        return None
    if target.property("noTouchKeyboard") or not target.isEnabled() or target.isReadOnly():
        return None
    if isinstance(target, QDateEdit):
        return target, _edit_date
    if isinstance(target, (QSpinBox, QDoubleSpinBox)):
        return (target, _edit_number) if widget is not target else None
    if isinstance(target, QLineEdit):
        return target, _edit_text
    return None


class TouchSupport(QObject):
    DRAG_PIXELS = 16

    def __init__(self, app):
        super().__init__(app)
        self.open = False
        self._reset()
        app.installEventFilter(self)

    def _reset(self):
        self.pressed, self.area, self.start, self.last, self.dragging = None, None, None, None, False

    @staticmethod
    def _scroll_area(widget):
        while widget is not None and not widget.isWindow():
            if isinstance(widget, QScrollBar):
                return None
            if isinstance(widget, QAbstractScrollArea):
                bars = (widget.verticalScrollBar(), widget.horizontalScrollBar())
                if any(bar.maximum() > bar.minimum() for bar in bars):
                    return widget
            widget = widget.parentWidget()
        return widget if isinstance(widget, QAbstractScrollArea) else None

    def eventFilter(self, obj, event):
        kind = event.type()
        if not isinstance(obj, QWidget):
            return False
        if kind == QEvent.Type.Polish:
            if isinstance(obj, QTableView) and not isinstance(obj.parentWidget(), QCalendarWidget):
                obj.verticalHeader().setMinimumSectionSize(44)
            return False
        if kind not in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove,
                        QEvent.Type.MouseButtonRelease):
            return False

        position = event.globalPosition().toPoint()
        if kind == QEvent.Type.MouseButtonPress:
            if event.button() != Qt.MouseButton.LeftButton:
                return False
            if self.start != position:
                self._reset()
                self.pressed, self.start, self.last = obj, position, position
                self.area = self._scroll_area(obj)
            return False

        if kind == QEvent.Type.MouseMove:
            if self.area is None or not event.buttons() & Qt.MouseButton.LeftButton:
                return False
            if not self.dragging:
                if (position - self.start).manhattanLength() < self.DRAG_PIXELS:
                    return False
                self.dragging = True
                if isinstance(self.area, QAbstractItemView):
                    self.area.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
                    self.area.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            delta: QPoint = position - self.last
            self.last = position
            vertical, horizontal = self.area.verticalScrollBar(), self.area.horizontalScrollBar()
            vertical.setValue(vertical.value() - delta.y())
            rtl = self.area.layoutDirection() == Qt.LayoutDirection.RightToLeft
            horizontal.setValue(horizontal.value() + (delta.x() if rtl else -delta.x()))
            return True

        dragged, pressed = self.dragging, self.pressed
        self._reset()
        if dragged:
            if isinstance(pressed, QPushButton):
                pressed.setDown(False)
            return True
        if (obj is pressed and event.button() == Qt.MouseButton.LeftButton and not self.open
                and obj.rect().contains(event.position().toPoint())):
            found = _input_target(obj)
            if found:
                self.open = True
                QTimer.singleShot(0, lambda: self._open(*found))
        return False

    def _open(self, widget, editor):
        try:
            editor(widget)
        except RuntimeError:
            pass
        finally:
            self.open = False


def install_touch(app):
    app.touch_support = TouchSupport(app)
