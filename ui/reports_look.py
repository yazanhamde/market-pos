from PySide6.QtWidgets import QTableWidget, QHeaderView, QTabWidget

STYLE = """
QTabWidget#subTabs::pane { border: none; border-top: 1px solid rgba(124,138,168,0.35); }
QTabWidget#subTabs > QTabBar::tab { background: transparent; border: none; border-radius: 0;
    border-bottom: 3px solid transparent; color: #8592AD; margin: 0 2px; padding: 9px 18px; }
QTabWidget#subTabs > QTabBar::tab:selected { color: #3B82F6; border-bottom: 3px solid #3B82F6; font-weight: bold; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 28px; height: 28px; border: 2px solid #7C8AA8; border-radius: 4px; }
QCheckBox::indicator:checked { background: #2563EB; border-color: #93B4F8; }
QPushButton { min-height: 22px; }
"""


def apply_look(screen):
    screen.setStyleSheet(STYLE)
    for group in screen.tabs.findChildren(QTabWidget):
        group.setObjectName("subTabs")
        group.setStyleSheet(STYLE)
    for table in screen.findChildren(QTableWidget):
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(40)
    header = screen.daily_orders_table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    for column in (0, 1):
        header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
