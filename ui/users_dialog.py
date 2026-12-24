from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
                               QPushButton, QInputDialog, QMessageBox, QLineEdit)
from PySide6.QtCore import Qt

from database import data_access as db
from database.db_setup import connect

ROLES = {"كاشير": "cashier", "مدير": "admin"}


class UsersDialog(QDialog):
    def __init__(self, current_user, parent=None):
        super().__init__(parent)
        self.me = current_user["id"]
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("المستخدمين")
        self.resize(520, 420)
        root = QVBoxLayout(self)
        self.list = QListWidget()
        root.addWidget(self.list)
        row = QHBoxLayout()
        root.addLayout(row)
        for text, action in (("مستخدم جديد", self.add), ("كلمة سر جديدة", self.reset),
                             ("تعطيل / تفعيل", self.toggle)):
            button = QPushButton(text)
            button.setMinimumHeight(40)
            button.clicked.connect(action)
            row.addWidget(button)
        delete_btn = QPushButton("حذف موظف")
        delete_btn.setObjectName("dangerBtn")
        delete_btn.setMinimumHeight(40)
        delete_btn.clicked.connect(self.delete)
        root.addWidget(delete_btn)
        self.reload()

    def reload(self):
        with connect() as conn:
            users = conn.execute("SELECT id, full_name, username, role, is_active FROM users WHERE username NOT LIKE '%#محذوف%' ORDER BY id").fetchall()
        self.list.clear()
        for u in users:
            role = "مدير" if u["role"] == "admin" else "كاشير"
            off = "" if u["is_active"] else "   (معطّل)"
            item = QListWidgetItem(f"{u['full_name']}  •  {u['username']}  •  {role}{off}")
            item.setData(Qt.ItemDataRole.UserRole, dict(u))
            self.list.addItem(item)

    def selected(self):
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def ask(self, label, password=False):
        mode = QLineEdit.EchoMode.Password if password else QLineEdit.EchoMode.Normal
        text, ok = QInputDialog.getText(self, "المستخدمين", label, mode)
        return text.strip() if ok else ""

    def ask_password(self):
        password = self.ask("كلمة سر مؤقتة (4 خانات على الأقل):", True)
        if password and len(password) < 4:
            QMessageBox.warning(self, "تنبيه", "كلمة السر قصيرة.")
            return ""
        return password

    def add(self):
        name = self.ask("اسم الموظف:")
        username = self.ask("اسم الدخول:") if name else ""
        if not username:
            return
        if db.username_exists(username):
            QMessageBox.warning(self, "تنبيه", "اسم الدخول مستعمل.")
            return
        password = self.ask_password()
        if not password:
            return
        role, ok = QInputDialog.getItem(self, "المستخدمين", "الدور:", list(ROLES), 0, False)
        if ok:
            db.add_user(name, username, password, ROLES[role], self.me)
            self.reload()

    def reset(self):
        user = self.selected()
        password = self.ask_password() if user else ""
        if password:
            db.admin_reset_password(user["id"], password, self.me)
            QMessageBox.information(self, "تم", "بيغيّرها أول ما يسجل دخول.")

    def delete(self):
        user = self.selected()
        if not user:
            QMessageBox.information(self, "حذف", "اختر الموظف من القائمة أولاً.")
            return
        if user["id"] == self.me:
            QMessageBox.warning(self, "تنبيه", "ما بتقدر تحذف حسابك.")
            return
        if db.get_open_shift(user["id"]):
            QMessageBox.warning(self, "تنبيه", "هاد الموظف عنده شِفت مفتوح. لازم يقفله قبل الحذف.")
            return
        if QMessageBox.question(
                self, "تأكيد الحذف",
                f"حذف {user['full_name']}؟\nفواتيره وشِفتاته بتضل بالتقارير."
        ) == QMessageBox.StandardButton.Yes:
            db.delete_user(user["id"], self.me)
            self.reload()

    def toggle(self):
        user = self.selected()
        if not user:
            return
        if user["id"] == self.me:
            QMessageBox.warning(self, "تنبيه", "ما بتقدر تعطّل حسابك.")
            return
        db.set_user_active(user["id"], 0 if user["is_active"] else 1, self.me)
        self.reload()
