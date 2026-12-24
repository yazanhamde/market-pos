from PySide6.QtWidgets import QInputDialog, QLineEdit, QMessageBox, QPushButton

from database.users import verify_admin_password
from database.wipe import wipe
from utils.backup import run_backup


def wipe_button(parent, text, scope, warning, admin, after):
    button = QPushButton(text)
    button.setObjectName("dangerBtn")
    button.setAutoDefault(False)

    def clicked():
        password, ok = QInputDialog.getText(
            parent, text, f"{warning}\n\nكلمة سر المدير للتأكيد:", QLineEdit.EchoMode.Password)
        if not ok:
            return
        try:
            if not verify_admin_password(password, admin["id"], text):
                raise ValueError("كلمة السر غلط.")
            run_backup()
            wipe(scope, admin["id"])
        except Exception as e:
            QMessageBox.critical(parent, "ما انمسح إشي", str(e))
            return
        after()
        QMessageBox.information(parent, "تم", "تم المسح. في نسخة احتياطية من قبل المسح.")

    button.clicked.connect(clicked)
    return button
