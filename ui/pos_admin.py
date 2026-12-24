import logging
from PySide6.QtWidgets import (QApplication, QMessageBox, QInputDialog, QLineEdit)
from ui.suppliers_dialog import SuppliersDialog
from database import access
from database import suppliers
from database.throttle import TooManyAttempts
from database.data_access import (verify_admin_password, get_setting, set_setting)
from utils.time_utils import jordan_now


class PosAdminMixin:
    def _refresh_supplier_alert(self):
        due = suppliers.due_today()
        names = "، ".join(f"{d['name']} ({d['kind']})" for d in due[:3])
        more = f" و{len(due) - 3} غيرهم" if len(due) > 3 else ""
        self.supplier_alert.setText(f"موعد اليوم: {names}{more}")
        self.supplier_alert.setVisible(bool(due))

    def _open_suppliers(self):
        self._open_admin_dialog("الموردين", lambda: SuppliersDialog(self).exec())
        self._refresh_supplier_alert()

    def _grant_admin(self, title):
        if self.current_user["role"] == "admin":
            return True
        approved = self._admin_approved(title)
        logging.getLogger(__name__).warning(
            "admin approval %s | screen=%s | cashier=%s",
            "granted" if approved else "denied", title, self.current_user.get("username"))
        return approved

    def _acting_admin(self):
        return self.current_user if self.current_user["role"] == "admin" else self._approved_admin

    def _open_admin_dialog(self, title, open_dialog):
        if not self._grant_admin(title):
            return
        previous, access.role = access.role, "admin"
        try:
            open_dialog()
        finally:
            access.role = previous

    def _open_admin_screen(self, title, show_screen):
        if self.cart:
            QMessageBox.information(self, title, "خلّص الفاتورة الحالية أو ألغيها أولاً.")
            return
        if not self._grant_admin(title):
            return
        access.role = "admin"
        show_screen()

    def _supplier_popup(self):
        due = suppliers.due_today()
        today = jordan_now().date().isoformat()
        if (not due or not self.isVisible() or QApplication.activeModalWidget()
                or get_setting("supplier_popup_date", "") == today):
            return
        set_setting("supplier_popup_date", today)
        lines = "\n".join(f"• {d['name']} ({d['kind']})  {d['phone']}" for d in due)
        QMessageBox.information(self, "تذكير اليوم", f"اليوم موعد:\n{lines}")

    def _admin_approved(self, title):
        password, ok = QInputDialog.getText(self, title, "كلمة سر المدير:", QLineEdit.EchoMode.Password)
        if not ok:
            return False
        try:
            admin = verify_admin_password(password, self.current_user["id"], title)
        except TooManyAttempts as e:
            QMessageBox.warning(self, "انتظر", str(e))
            return False
        if admin:
            self._approved_admin = admin
            return True
        QMessageBox.warning(self, "خطأ", "كلمة السر غير صحيحة.")
        return False
