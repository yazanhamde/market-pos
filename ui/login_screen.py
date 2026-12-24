from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QLineEdit,
                              QPushButton, QMessageBox, QFrame,
                              QHBoxLayout, QCheckBox)
from PySide6.QtCore import Qt
from database.data_access import verify_login
from database.throttle import TooManyAttempts
from utils.app_info import DISPLAY_NAME


from ui.icons import pixmap


class LoginScreen(QWidget):
    def __init__(self, on_login_success):
        super().__init__()
        self.on_login_success = on_login_success
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.init_ui()

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("card")
        row = QHBoxLayout(card)
        row.setContentsMargins(1, 1, 1, 1)
        row.setSpacing(0)

        brand = QFrame()
        brand.setObjectName("brandPanel")
        brand.setStyleSheet(
            "QFrame#brandPanel { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            " stop:0 #2563EB, stop:1 #172554); border-radius: 13px; }"
            "QLabel { color: white; background: transparent; }")
        side = QVBoxLayout(brand)
        side.setContentsMargins(32, 32, 32, 32)
        side.setSpacing(10)
        side.addStretch()
        for text, style in (("", "font-size: 110px;"),
                            (DISPLAY_NAME, "font-size: 64px; font-weight: 800;"),
                            ("نظام كاشير السوبر ماركت", "font-size: 26px;")):
            label = QLabel(text)
            if not text:
                label.setPixmap(pixmap("cart", "#3B82F6", 130))
            label.setStyleSheet(style)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            side.addWidget(label)
        side.addStretch()

        form = QVBoxLayout()
        form.setContentsMargins(48, 40, 48, 40)
        form.setSpacing(12)
        form.addStretch()

        title = QLabel("أهلاً بك")
        title.setObjectName("titleLabel")
        title.setStyleSheet("font-size: 44px;")
        form.addWidget(title)
        form.addWidget(QLabel("أدخل اسم الدخول وكلمة السر"))
        form.addSpacing(12)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("اسم الدخول")
        self.username_input.setMinimumHeight(56)
        self.username_input.returnPressed.connect(lambda: self.password_input.setFocus())
        form.addWidget(self.username_input)

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("كلمة السر")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setMinimumHeight(56)
        self.password_input.returnPressed.connect(self.handle_login)
        form.addWidget(self.password_input)

        show = QCheckBox("إظهار كلمة السر")
        show.toggled.connect(lambda on: self.password_input.setEchoMode(
            QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        form.addWidget(show)

        login_btn = QPushButton("تسجيل الدخول")
        login_btn.setMinimumHeight(60)
        login_btn.clicked.connect(self.handle_login)
        form.addWidget(login_btn)
        form.addStretch()

        panel = QWidget()
        panel.setLayout(form)
        panel.setObjectName("loginForm")
        panel.setStyleSheet("QWidget#loginForm { background: transparent; } QLabel, QCheckBox, QLineEdit, QPushButton { font-size: 18px; }")
        panel.setMaximumWidth(620)
        side_form = QHBoxLayout()
        side_form.addStretch(1)
        side_form.addWidget(panel, 20)
        side_form.addStretch(1)

        row.addWidget(brand, 1)
        row.addLayout(side_form, 1)
        outer.addWidget(card)
        self.username_input.setFocus()

    def handle_login(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()

        if not username or not password:
            QMessageBox.warning(self, "تنبيه", "الرجاء إدخال اسم الدخول وكلمة السر")
            return

        try:
            user = verify_login(username, password)
        except TooManyAttempts as e:
            self.password_input.clear()
            QMessageBox.warning(self, "انتظر", str(e))
            return
        if user:
            self.password_input.clear()
            self.on_login_success(user)
        else:
            QMessageBox.critical(self, "خطأ", "اسم الدخول أو كلمة السر غير صحيحة")
            self.password_input.clear()
