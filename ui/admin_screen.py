from PySide6.QtWidgets import (QWidget, QVBoxLayout, QGridLayout, QLabel, QPushButton,
                               QMessageBox, QApplication)
from PySide6.QtCore import Qt

from database.data_access import return_order, set_setting, get_setting
from ui.debts_dialog import DebtsDialog
from ui.expense_dialog import ExpenseDialog
from ui.suppliers_dialog import SuppliersDialog
from ui.users_dialog import UsersDialog
from ui.all_invoices_dialog import AllInvoicesDialog
from ui.return_dialog import ReturnInvoiceDialog
from ui.style import apply_theme, is_dark


class AdminScreen(QWidget):
    def __init__(self, current_user, on_products, on_reports, on_settings, on_logout):
        super().__init__()
        self.current_user = current_user
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel(f"{current_user['full_name']} — الإدارة")
        title.setObjectName("titleLabel")
        root.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        backup_error = get_setting("backup_error", "")
        if backup_error:
            alert = QLabel(f"تنبيه النسخ الاحتياطي: {backup_error}\nافتح الإعدادات وأعد المحاولة.")
            alert.setObjectName("backupAlert")
            alert.setWordWrap(True)
            alert.setStyleSheet("background: #B3261E; color: white; padding: 10px; border-radius: 8px;")
            root.addWidget(alert)
        grid = QGridLayout()
        root.addLayout(grid)
        buttons = (
            ("التقارير", on_reports), ("إدارة المنتجات", on_products),
            ("المستخدمين", lambda: UsersDialog(current_user, self).exec()),
            ("الإعدادات", on_settings),
            ("كل الفواتير", lambda: AllInvoicesDialog(current_user, parent=self).exec()),
            ("مرتجع", self.do_return),
            ("دفتر الديون", lambda: DebtsDialog(None, self).exec()),
            ("الموردين", lambda: SuppliersDialog(self).exec()),
            ("المصاريف", lambda: ExpenseDialog(current_user, parent=self).exec()),
            ("الوضع الليلي", self.toggle_theme), ("تسجيل خروج", on_logout))
        for i, (text, action) in enumerate(buttons):
            button = QPushButton(text)
            button.setObjectName("navBtn")
            button.setMinimumSize(240, 70)
            button.clicked.connect(lambda _=False, a=action: a())
            grid.addWidget(button, i // 2, i % 2)

    def toggle_theme(self):
        apply_theme(QApplication.instance(), dark=not is_dark())
        set_setting("dark_mode", "1" if is_dark() else "0")

    def do_return(self):
        dialog = ReturnInvoiceDialog(None, self)
        if not dialog.exec():
            return
        order, reason = dialog.get_result()
        if order and QMessageBox.question(
                self, "تأكيد الاسترجاع",
                f"استرجاع الفاتورة {order['order_number']} بقيمة {order['total_amount']:.3f}؟"
        ) == QMessageBox.StandardButton.Yes:
            success, msg = return_order(order["id"], self.current_user["id"], reason)
            (QMessageBox.information if success else QMessageBox.warning)(self, "مرتجع", msg)
