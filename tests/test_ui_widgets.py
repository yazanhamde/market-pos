from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QPushButton, QSpinBox, QWidget

from ui import icons, style, touch
from ui.calc_pad import CalcPad
from ui.invoice_dialog import build_invoice
from ui.scan import ScanCatcher
from ui.widgets import SmartDoubleSpinBox, get_double_input


def press(widget, key, text=""):
    QApplication.sendEvent(widget, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier, text))


def test_comma_works_as_decimal_point():
    spin = SmartDoubleSpinBox()
    spin.setMaximum(100)
    assert spin.valueFromText("5,25") == 5.25
    spin.lineEdit().clear()
    press(spin, Qt.Key.Key_5, "5")
    press(spin, Qt.Key.Key_Comma, ",")
    press(spin, Qt.Key.Key_2, "2")
    assert spin.text() == "5.2"


def test_double_input_cancel():
    assert get_double_input(None, "t", "l", value=3) == (3.0, False)


def test_calc_pad():
    spin = SmartDoubleSpinBox()
    spin.setMaximum(100)
    pad = CalcPad([("x", spin)])
    for key in "12.345":
        pad.press(key)
    assert spin.value() == 12.34
    pad.press("⌫")
    assert spin.value() == 12.3
    pad.press("C")
    for key in "999":
        pad.press(key)
    assert spin.value() == 99


def test_scanner_reads_fast_keys():
    window, codes = QWidget(), []
    catcher = ScanCatcher(window, codes.append)
    window.show()
    QApplication.processEvents()
    for char in "12345":
        press(window, Qt.Key.Key_0, char)
    press(window, Qt.Key.Key_Return, "\r")
    QApplication.instance().removeEventFilter(catcher)
    window.close()
    assert codes == ["12345"]


def test_touch_keyboard_types_and_deletes():
    keyboard = touch.TouchKeyboard(None, "الاسم")
    keyboard._type("ا")
    keyboard._type("ب")
    keyboard._backspace()
    assert keyboard.text() == "ا"
    keyboard._clear()
    assert keyboard.text() == ""
    keyboard._set_lang("en")
    keyboard._toggle_shift()


def test_touch_targets_skip_readonly_fields():
    edit = QLineEdit()
    assert touch._input_target(edit)[1] is touch._edit_text
    edit.setReadOnly(True)
    assert touch._input_target(edit) is None
    assert touch._input_target(QSpinBox()) is None
    assert touch._input_target(QPushButton()) is None


def test_theme_and_icons():
    app = QApplication.instance()
    style.apply_theme(app, dark=True)
    assert style.is_dark() and style.tint("#ffffff").isValid()
    style.apply_theme(app, dark=False)
    assert not style.is_dark()
    assert not icons.pixmap("cart", "#000000", 16).isNull()
    assert icons.icon_name("لا شي هون xyz") is None


def test_invoice_dialog_builds():
    order = {"order_number": "1", "status": "مرتجعة", "subtotal": 1, "total_amount": 1,
             "items": [{"product_name_snapshot": "x", "quantity": 1, "line_total": 1,
                        "options_snapshot": "y"}]}
    assert isinstance(build_invoice(None, order), QDialog)
