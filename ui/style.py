import re

from PySide6.QtCore import QLocale
from PySide6.QtGui import QColor, QPalette

COLORS = {
    "primary": "#2563EB",
    "primary_dark": "#1E40AF",
    "primary_light": "#93B4F8",
    "accent": "#2563EB",
    "accent_dark": "#1E40AF",
    "accent_light": "#E8EFFD",
    "bg": "#F5F7FB",
    "bg_alt": "#EEF1F7",
    "card_bg": "#FFFFFF",
    "border": "#DDE3EE",
    "text": "#172033",
    "text_muted": "#5B6478",
    "success": "#15803D",
    "success_dark": "#166534",
    "danger": "#DC2626",
    "danger_dark": "#B91C1C",
    "warning": "#E0902B",
    "white": "#FFFFFF",
}

MAIN_STYLESHEET = f"""
* {{
    font-family: 'Segoe UI Variable Text', 'Segoe UI', 'Tahoma', 'Arial';
    outline: none;
}}

QWidget {{
    background-color: {COLORS['bg']};
    color: {COLORS['text']};
    font-size: 14px;
}}

QLabel, QCheckBox, QRadioButton {{
    background: transparent;
}}

QMainWindow {{
    background-color: {COLORS['bg']};
}}

/* ===================== أزرار ===================== */
QPushButton {{
    background-color: {COLORS['primary']};
    color: {COLORS['white']};
    border: none;
    border-radius: 10px;
    padding: 8px 12px;
    font-size: 14px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {COLORS['primary_dark']};
}}

QPushButton:pressed {{
    background-color: {COLORS['primary_dark']};
    padding-top: 12px;
}}

QPushButton:disabled {{
    background-color: #C5CBD3;
    color: #F5F6F8;
}}

QPushButton#dangerBtn {{
    background-color: {COLORS['danger']};
}}
QPushButton#dangerBtn:hover {{
    background-color: {COLORS['danger_dark']};
}}

QPushButton#successBtn {{
    background-color: {COLORS['success']};
    font-size: 15px;
    padding: 14px 18px;
}}
QPushButton#successBtn:hover {{
    background-color: {COLORS['success_dark']};
}}

QPushButton#secondaryBtn {{
    background-color: {COLORS['card_bg']};
    color: {COLORS['primary_dark']};
    border: 1.5px solid {COLORS['border']};
}}
QPushButton#secondaryBtn:hover {{
    background-color: {COLORS['bg_alt']};
}}

QPushButton#productBtn {{
    background-color: {COLORS['card_bg']};
    color: {COLORS['text']};
    border: 1.5px solid {COLORS['border']};
    border-radius: 14px;
    padding: 16px 10px;
    font-size: 15px;
    font-weight: 700;
    min-height: 78px;
    text-align: center;
}}

QPushButton#productBtn:hover {{
    background-color: {COLORS['accent_light']};
    border: 1.5px solid {COLORS['accent']};
    color: {COLORS['primary_dark']};
}}

QPushButton#productBtn:pressed {{
    background-color: {COLORS['accent']};
    color: white;
}}

/* ===================== حقول الإدخال ===================== */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
    background-color: {COLORS['white']};
    border: 1.5px solid {COLORS['border']};
    border-radius: 8px;
    padding: 9px 10px;
    font-size: 14px;
    selection-background-color: {COLORS['accent']};
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {{
    border: 1.5px solid {COLORS['primary']};
    background-color: #FFFFFF;
}}

QLineEdit:hover, QComboBox:hover {{
    border: 1.5px solid {COLORS['primary_light']};
}}

QComboBox::drop-down {{
    border: none;
    width: 26px;
}}

QComboBox QAbstractItemView {{
    background-color: {COLORS['white']};
    border: 1px solid {COLORS['border']};
    selection-background-color: {COLORS['accent_light']};
    selection-color: {COLORS['text']};
    padding: 4px;
}}

QDoubleSpinBox#bigNumberInput {{
    font-size: 24px;
    font-weight: 700;
    padding: 14px;
    border-radius: 10px;
    border: 2px solid {COLORS['primary']};
}}

QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
QSpinBox::up-button, QSpinBox::down-button {{
    width: 20px;
}}

QLabel#dialogLabel {{
    font-size: 15px;
    font-weight: 600;
    color: {COLORS['primary_dark']};
}}

/* ===================== عناوين وتسميات ===================== */
QLabel#titleLabel {{
    font-size: 21px;
    font-weight: 700;
    color: {COLORS['primary_dark']};
    padding: 2px 0;
}}

QLabel#clockLabel {{
    font-size: 13px;
    font-weight: 600;
    color: {COLORS['primary']};
    padding: 2px 10px;
    letter-spacing: 0.5px;
}}

QLabel#totalLabel {{
    font-size: 25px;
    font-weight: 800;
    color: {COLORS['primary_dark']};
    padding: 6px 0;
}}

/* ===================== الجداول ===================== */
QTableWidget {{
    background-color: {COLORS['white']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    gridline-color: {COLORS['bg_alt']};
    alternate-background-color: {COLORS['bg']};
    selection-background-color: {COLORS['accent_light']};
    selection-color: {COLORS['text']};
}}

QTableWidget::item {{
    padding: 6px;
    border-bottom: 1px solid {COLORS['bg_alt']};
}}

QHeaderView::section {{
    background-color: {COLORS['primary']};
    color: {COLORS['white']};
    padding: 10px 8px;
    border: none;
    font-weight: 700;
    font-size: 13px;
}}

QHeaderView::section:first {{
    border-top-right-radius: 10px;
}}
QHeaderView::section:last {{
    border-top-left-radius: 10px;
}}

/* ===================== تبويبات ===================== */
QTabWidget::pane {{
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    background-color: {COLORS['card_bg']};
    top: -1px;
}}

QTabBar::tab {{
    background: {COLORS['bg_alt']};
    color: {COLORS['text_muted']};
    padding: 11px 22px;
    margin: 2px 3px 0 3px;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    font-weight: 700;
    font-size: 13.5px;
}}

QTabBar::tab:hover {{
    background: {COLORS['accent_light']};
}}

QTabBar::tab:selected {{
    background: {COLORS['primary']};
    color: {COLORS['white']};
}}

/* ===================== بطاقات ===================== */
QFrame#card {{
    background-color: {COLORS['card_bg']};
    border-radius: 14px;
    border: 1px solid {COLORS['border']};
}}

/* ===================== قوائم ===================== */
QListWidget {{
    background-color: {COLORS['white']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    padding: 4px;
}}

QListWidget::item {{
    padding: 9px 8px;
    border-radius: 6px;
    margin: 2px;
}}

QListWidget::item:selected {{
    background-color: {COLORS['accent']};
    color: {COLORS['white']};
}}

QListWidget::item:hover {{
    background-color: {COLORS['accent_light']};
}}

/* ===================== نوافذ حوارية ===================== */
QDialog {{
    background-color: {COLORS['bg']};
}}

QDialogButtonBox QPushButton {{
    min-width: 90px;
}}

QRadioButton, QCheckBox {{
    font-size: 14px;
    padding: 4px;
    spacing: 8px;
}}

QRadioButton::indicator, QCheckBox::indicator {{
    width: 18px;
    height: 18px;
}}

/* ===================== أشرطة التمرير ===================== */
QScrollBar:vertical {{
    background: {COLORS['bg_alt']};
    width: 12px;
    border-radius: 6px;
}}
QScrollBar::handle:vertical {{
    background: {COLORS['accent']};
    border-radius: 6px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {COLORS['primary']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background: {COLORS['bg_alt']};
    height: 12px;
    border-radius: 6px;
}}
QScrollBar::handle:horizontal {{
    background: {COLORS['accent']};
    border-radius: 6px;
    min-width: 24px;
}}

/* ===================== شريط الحالة/التلميحات ===================== */
QToolTip {{
    background-color: {COLORS['primary_dark']};
    color: {COLORS['white']};
    border: none;
    padding: 6px 10px;
    border-radius: 6px;
    font-size: 12.5px;
}}

/* ===================== أزرار الاختصارات السريعة ===================== */
QPushButton#shortcutHintBtn {{
    background-color: {COLORS['bg_alt']};
    color: {COLORS['text_muted']};
    border: 1px solid {COLORS['border']};
    border-radius: 4px;
    padding: 2px 6px;
    font-size: 11px;
    min-height: 20px;
    max-height: 24px;
}}
QPushButton#shortcutHintBtn:hover {{
    background-color: {COLORS['primary']};
    color: {COLORS['white']};
    border-color: {COLORS['primary']};
}}

/* ===== التحديث العصري ===== */
QPushButton {{ min-height: 22px; }}
QLineEdit, QComboBox, QDateEdit {{ min-height: 24px; border-radius: 10px; }}
QPushButton#navBtn {{ padding: 7px 8px; background: white; color: #172033; border: 1px solid #DDE3EE; }}
QPushButton#navBtn:hover {{ background: #E8EFFD; border-color: #2563EB; }}
QPushButton#productBtn {{ min-height: 128px; max-height: 128px; font-size: 14px; padding: 4px; border-radius: 16px; }}
QPushButton#productBtn[stock="yellow"] {{ background: #FEF6DC; border: 2px solid #F2C14E; }}
QPushButton#productBtn[stock="red"] {{ background: #FDECEC; border: 2px solid #F19999; color: #8F1D1D; }}
QPushButton#productBtn:hover {{ border: 2px solid #2563EB; }}
QHeaderView::section {{ background: #EEF1F7; color: #172033; border-bottom: 2px solid #DDE3EE; }}
QTableWidget::item {{ padding: 9px 6px; }}
QTabWidget::pane {{ border: none; background: transparent; }}
QTabBar::tab {{ background: white; border: 1px solid #DDE3EE; border-radius: 18px; margin: 4px; padding: 8px 14px; font-size: 14px; }}
QTabBar::tab:selected {{ background: #2563EB; color: white; border-color: #2563EB; }}
QScrollArea {{ border: none; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{ background: #B8C2D6; }}
/* مربعات المنتجات مثل مفاتيح الآلة الحاسبة */
QPushButton#productBtn {{ border: 1px solid #DDE3EE; border-bottom: 5px solid #C3CCDD; }}
QPushButton#productBtn:hover {{ border: 1px solid #5B86C4; border-bottom: 5px solid #5B86C4; }}
QPushButton#productBtn:pressed {{ border-bottom-width: 2px; margin-top: 3px; }}
QPushButton#productBtn[stock="yellow"] {{ border: 1px solid #F2C14E; border-bottom: 5px solid #F2C14E; }}
QPushButton#productBtn[stock="red"] {{ border: 1px solid #F19999; border-bottom: 5px solid #F19999; }}

/* ===== شاشة اللمس: أهداف أكبر للإصبع ===== */
QPushButton {{ min-height: 30px; }}
QLineEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox {{ min-height: 30px; }}
QComboBox::drop-down {{ width: 44px; }}
QComboBox QAbstractItemView::item {{ min-height: 44px; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
QSpinBox::up-button, QSpinBox::down-button {{ width: 40px; }}
QRadioButton, QCheckBox {{ min-height: 40px; font-size: 16px; }}
QRadioButton::indicator, QCheckBox::indicator {{ width: 28px; height: 28px; }}
QListWidget::item {{ padding: 13px 8px; }}
QTabBar::tab {{ min-height: 30px; padding: 8px 18px; }}
QScrollBar:vertical {{ width: 26px; }}
QScrollBar:horizontal {{ height: 26px; }}
QScrollBar::handle:vertical {{ min-height: 60px; }}
QScrollBar::handle:horizontal {{ min-width: 60px; }}
QCalendarWidget QToolButton {{ min-height: 44px; min-width: 70px; font-size: 18px; }}
QCalendarWidget QAbstractItemView {{ font-size: 18px; }}
"""


_DARK_BG = {
    "#f5f7fb": "#0f1420", "#eef1f7": "#222b3d", "#ffffff": "#1d2638", "white": "#1d2638",
    "#e8effd": "#24365c", "#fef6dc": "#3d3315", "#fdecec": "#43222a",
    "#c5cbd3": "#3a4254", "#b8c2d6": "#465371",
}
_DARK_FG = {
    "#172033": "#e6eaf3", "#5b6478": "#9aa5bd", "#1e40af": "#93b4f8",
    "#2563eb": "#7aa2f7", "#8f1d1d": "#ffb4b4", "#f5f6f8": "#8b94a8",
}
_DARK_BORDER = {"#dde3ee": "#38445c", "#c3ccdd": "#0a0d15"}
_DARK_TINTS = {
    "#d4edda": "#1e3d2a", "#fff3cd": "#3d3315", "#f8d7da": "#43222a",
    "#dbeafe": "#1e3358", "#dcfce7": "#1e3d2a", "#fef9c3": "#3d3815",
    "#fce7f3": "#43223a", "#ede9fe": "#2e2852", "#ffedd5": "#43301c",
    "#155724": "#7ddc9a", "#856404": "#f2cf66", "#721c24": "#ff9d9d",
}

_dark = False


def is_dark():
    return _dark


def tint(color):
    name = QColor(color).name()
    return QColor(_DARK_TINTS.get(name, name) if _dark else name)


def _darken_stylesheet(qss):
    def declaration(m):
        prop, value = m.group(1), m.group(2)
        if "background" in prop or prop == "gridline-color":
            table = _DARK_BG
        elif prop in ("color", "selection-color"):
            table = _DARK_FG
        elif prop.startswith("border"):
            table = _DARK_BORDER
        else:
            return m.group(0)
        value = re.sub(r"#[0-9A-Fa-f]{6}|\bwhite\b",
                       lambda c: table.get(c.group(0).lower(), c.group(0)), value)
        return f"{prop}: {value};"

    return re.sub(r"([\w-]+)\s*:\s*([^;{}]+);", declaration, qss)


def apply_theme(app, dark=False):
    global _dark
    _dark = dark
    app.setStyle("Fusion")
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedKingdom))
    p = QPalette()
    role = QPalette.ColorRole
    for r, key, table in (
            (role.Window, "bg", _DARK_BG), (role.WindowText, "text", _DARK_FG),
            (role.Base, "white", _DARK_BG), (role.AlternateBase, "bg", _DARK_BG),
            (role.Text, "text", _DARK_FG), (role.Button, "card_bg", _DARK_BG),
            (role.ButtonText, "text", _DARK_FG), (role.ToolTipBase, "primary_dark", {}),
            (role.ToolTipText, "white", {}), (role.Highlight, "primary", {}),
            (role.HighlightedText, "white", {}), (role.PlaceholderText, "text_muted", _DARK_FG)):
        color = COLORS[key]
        p.setColor(r, QColor(table.get(color.lower(), color) if dark else color))
    app.setPalette(p)
    app.setStyleSheet(_darken_stylesheet(MAIN_STYLESHEET) if dark else MAIN_STYLESHEET)
