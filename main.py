import sys
import os
import logging
import traceback
from utils.time_utils import jordan_now_str

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def setup_logging():
    from database.db_setup import APP_DATA_DIR
    logs_dir  = os.path.join(APP_DATA_DIR, "logs")
    os.makedirs(logs_dir, exist_ok=True)

    log_file = os.path.join(logs_dir, "app.log")

    fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)-25s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    try:
        from logging.handlers import TimedRotatingFileHandler
        file_handler = TimedRotatingFileHandler(
            log_file,
            when="midnight",
            interval=1,
            backupCount=7,
            encoding="utf-8"
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(fmt)
    except Exception:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(fmt)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(fmt)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    return log_file


def _handle_uncaught_exception(exc_type, exc_value, exc_tb):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    logger = logging.getLogger("market_pos.main")
    logger.critical(
        "خطأ غير متوقع أوقف البرنامج!\n" +
        "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    )


from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget, QMessageBox, QScrollArea
from PySide6.QtCore import Qt

from utils.app_info import DISPLAY_NAME

from database.db_setup import create_database
from database.data_access import get_open_shift, get_resumable_shift_today, resume_shift, get_setting
from database import access
from ui.icons import install_icons
from ui.touch import install_touch
from ui.style import apply_theme
from ui.login_screen import LoginScreen
from ui.pos_screen import POSScreen
from ui.shift_screen import OpenShiftScreen, CloseShiftScreen
from ui.products_screen import ProductsManagementScreen
from ui.settings_screen import SettingsScreen
from ui.reports_screen import ReportsScreen
from ui.force_password_screen import ForcePasswordChangeScreen
from ui.admin_screen import AdminScreen
from utils.backup import backup_now, should_backup_today


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.logger = logging.getLogger("market_pos.main_window")
        self.setWindowTitle(f"{DISPLAY_NAME} — نظام كاشير السوبر ماركت")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(1200, 750)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.current_user = None
        self.current_shift_id = None

        self.show_login()

    def show_login(self):
        access.role = None
        self.current_user = None
        self.current_shift_id = None
        login = LoginScreen(on_login_success=self.handle_login_success)
        self._set_screen(login)

    def handle_login_success(self, user):
        self.current_user = user
        self.logger.info(f"تسجيل دخول ناجح — المستخدم: {user.get('username')} | الدور: {user.get('role')}")
        if user.get("must_change_password"):
            self.logger.info(f"إجبار تغيير كلمة السر — {user.get('username')}")
            self.show_force_password_change()
            return
        self._continue_after_login(user)

    def show_force_password_change(self):
        screen = ForcePasswordChangeScreen(self.current_user, on_done=self._continue_after_login)
        self._set_screen(screen)

    def _continue_after_login(self, user):
        self.current_user = user
        access.role = user["role"]

        open_shift_row = get_open_shift(user["id"])
        if user["role"] == "admin":
            if open_shift_row:
                self.current_shift_id = open_shift_row["id"]
                self._set_screen(CloseShiftScreen(user, self.current_shift_id,
                                                  on_shift_closed=self.show_home))
            else:
                self.show_home()
            return
        if open_shift_row:
            self.current_shift_id = open_shift_row["id"]
            self.logger.info(f"متابعة شِفت مفتوح ID={self.current_shift_id} — {user.get('username')}")
            self.show_pos_screen()
            return

        resumable = get_resumable_shift_today(user["id"])
        if resumable:
            ended_label = (resumable.get("ended_at") or "")[:16]
            answer = QMessageBox.question(
                self, "إكمال الشِفت السابق؟",
                f"عندك شِفت مقفول ({ended_label}).\n"
                "بدك تكمل عليه (تضل فواتيره ومبيعاته محفوظة ومرتبطة)؟\n"
                "أو تفضّل تبلش شِفت جديد من الصفر (الكاش والفواتير يرجعوا صفر)؟",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.current_shift_id = resume_shift(resumable["id"], user["id"])
                self.logger.info(f"استئناف شِفت ID={self.current_shift_id} — {user.get('username')}")
                self.show_pos_screen()
                return

        self.show_open_shift_screen()

    def show_open_shift_screen(self):
        screen = OpenShiftScreen(self.current_user, on_shift_opened=self.handle_shift_opened)
        self._set_screen(screen)

    def handle_shift_opened(self, shift_id):
        self.current_shift_id = shift_id
        self.logger.info(f"فُتح شِفت جديد ID={shift_id} — {self.current_user.get('username')}")
        self.show_pos_screen()

    def show_pos_screen(self):
        access.role = self.current_user["role"]
        screen = POSScreen(
            current_user=self.current_user,
            current_shift_id=self.current_shift_id,
            on_logout=self.handle_logout_request,
            on_manage_products=self.show_products_management,
            on_manage_settings=self.show_settings,
            on_view_reports=self.show_reports,
        )
        self._set_screen(screen)

    def show_home(self):
        if self.current_user["role"] != "admin":
            if get_open_shift(self.current_user["id"]):
                self.show_pos_screen()
            else:
                self._continue_after_login(self.current_user)
            return
        self._set_screen(AdminScreen(
            self.current_user, on_products=self.show_products_management,
            on_reports=self.show_reports, on_settings=self.show_settings,
            on_logout=self.show_login))

    def show_products_management(self):
        if access.role != "admin":
            return
        screen = ProductsManagementScreen(
            current_user=self.current_user,
            on_back=self.show_home,
        )
        self._set_screen(screen)

    def show_settings(self):
        if access.role != "admin":
            return
        screen = SettingsScreen(
            current_user=self.current_user,
            on_back=self.show_home,
            on_restored=self.show_login,
        )
        self._set_screen(screen)

    def show_reports(self):
        if access.role != "admin":
            return
        screen = ReportsScreen(
            current_user=self.current_user,
            on_back=self.show_home,
        )
        self._set_screen(screen)

    def handle_logout_request(self):
        screen = CloseShiftScreen(
            self.current_user, self.current_shift_id,
            on_shift_closed=self.show_login,
        )
        self._set_screen(screen)

    def _set_screen(self, widget):
        while self.stack.count() > 0:
            old = self.stack.widget(0)
            self.stack.removeWidget(old)
            old.deleteLater()
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        page.setWidget(widget)
        self.stack.addWidget(page)
        self.stack.setCurrentWidget(page)


def main():
    log_file = setup_logging()
    sys.excepthook = _handle_uncaught_exception

    logger = logging.getLogger("market_pos.main")
    logger.info("=" * 60)
    logger.info(f"تشغيل نظام كاشير السوبر ماركت — {jordan_now_str('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Python: {sys.version} | Platform: {sys.platform}")
    logger.info(f"ملف اللوج: {log_file}")
    logger.info("=" * 60)

    try:
        create_database()
        logger.info("قاعدة البيانات جاهزة ")
    except Exception as e:
        logger.critical(f"فشل إنشاء قاعدة البيانات: {e}", exc_info=True)
        QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, "خطأ بقاعدة البيانات",
                             f"ما قدرنا نجهّز قاعدة البيانات، وما تغيّرت بياناتك.\n{e}\n\nالتفاصيل: {log_file}")
        sys.exit(1)

    if should_backup_today():
        ok, error = backup_now()
        if ok:
            logger.info("النسخة الاحتياطية اليومية تمت بنجاح ")

    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("market.pos")
    app = QApplication(sys.argv)
    install_icons(app)
    install_touch(app)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    apply_theme(app, dark=get_setting("dark_mode", "0") == "1")

    window = MainWindow()
    window.showMaximized()

    logger.info("النافذة الرئيسية تشغّلت ")
    exit_code = app.exec()
    logger.info(f"انتهى التطبيق — exit code: {exit_code}")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
