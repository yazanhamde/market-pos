import time
from PySide6.QtWidgets import (QApplication, QAbstractSpinBox, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                              QTableWidget,
                              QTableWidgetItem, QTabWidget,
                              QHeaderView, QComboBox, QLineEdit, QDialog,
                              QListWidget)
from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QKeySequence, QColor, QShortcut
from ui.debts_dialog import DebtsDialog
from ui.expense_dialog import ExpenseDialog
from ui.users_dialog import UsersDialog
from ui.style import apply_theme, is_dark
from database.data_access import (set_setting)
from utils.time_utils import jordan_now
from ui.pos_admin import PosAdminMixin
from ui.pos_cart import PosCartMixin
from ui.pos_catalog import PosCatalogMixin
from ui.pos_checkout import PosCheckoutMixin
from ui.all_invoices_dialog import AllInvoicesDialog


class POSScreen(PosAdminMixin, PosCartMixin, PosCatalogMixin, PosCheckoutMixin, QWidget):
    def __init__(self, current_user, current_shift_id, on_logout, on_manage_products=None,
                 on_manage_settings=None, on_view_reports=None):
        super().__init__()
        self.current_user = current_user
        self.current_shift_id = current_shift_id
        self.on_logout = on_logout
        self.on_manage_products = on_manage_products
        self.on_manage_settings = on_manage_settings
        self.on_view_reports = on_view_reports
        self.cart = []
        self._last_order_id = None
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.init_ui()
        self._scan_buffer, self._scan_last = "", 0.0
        self._scan_field, self._scan_field_text = None, ""
        QApplication.instance().installEventFilter(self)
        self.load_categories()
        self.init_shortcuts()
        self.refresh_today_stats()

    def _update_clock(self):
        now = jordan_now()
        DAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
        day_name = DAYS_AR[now.weekday()]
        text = f"{day_name}  {now.strftime('%Y/%m/%d')}  |  {now.strftime('%I:%M:%S %p')}"
        text = text.replace("AM", "ص").replace("PM", "م")
        self.clock_label.setText(text)

    def eventFilter(self, obj, event):
        if event.type() != QEvent.Type.KeyPress or not self.isVisible():
            return False
        if QApplication.activeModalWidget() or QApplication.activePopupWidget():
            return False
        focus = QApplication.focusWidget()
        if obj is not (focus or self.window()):
            return False
        now = time.monotonic()
        fast = now - self._scan_last < 0.08

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            code, self._scan_buffer = self._scan_buffer, ""
            if not (fast and len(code) >= 4):
                return False
            if self._scan_field is not None:
                self._scan_field.setText(self._scan_field_text)
            self.barcode_input.setText(code)
            self.handle_barcode_scan()
            return True

        char = event.text()
        shortcut = event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
        if not char.strip() or not char.isprintable() or shortcut:
            return False
        if not fast or not self._scan_buffer:
            self._scan_buffer = ""
            self._scan_field = focus if isinstance(focus, QLineEdit) else None
            self._scan_field_text = self._scan_field.text() if self._scan_field else ""
        self._scan_buffer += char
        self._scan_last = now
        if not isinstance(focus, (QLineEdit, QAbstractSpinBox, QComboBox)):
            if self._scan_field is None:
                self._scan_field, self._scan_field_text = self.search_input, self.search_input.text()
            self.search_input.setFocus()
            self.search_input.insert(char)
            return True
        return False

    def _update_theme_btn(self):
        self.theme_btn.setText("فاتح" if is_dark() else "داكن")

    def _toggle_dark_mode(self):
        apply_theme(QApplication.instance(), dark=not is_dark())
        set_setting("dark_mode", "1" if is_dark() else "0")
        self._update_theme_btn()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(8)

        header = QHBoxLayout()
        user_label = QLabel(f"{self.current_user['full_name']}")
        user_label.setObjectName("titleLabel")
        header.addWidget(user_label)

        self.clock_label = QLabel()
        self.clock_label.setObjectName("clockLabel")
        self.clock_label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        self._update_clock()
        header.addWidget(self.clock_label)

        header.addStretch()
        my_invoices_btn = QPushButton("فواتيري")
        my_invoices_btn.setObjectName("navBtn")
        my_invoices_btn.clicked.connect(self.show_my_invoices)
        header.addWidget(my_invoices_btn)
        debts_btn = QPushButton("دفتر الديون")
        debts_btn.setObjectName("navBtn")
        debts_btn.clicked.connect(lambda: DebtsDialog(self.current_shift_id, self).exec())
        expense_btn = QPushButton("المصاريف")
        expense_btn.setObjectName("navBtn")
        expense_btn.clicked.connect(
            lambda: ExpenseDialog(self.current_user, self.current_shift_id, self).exec())
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("navBtn")
        self.theme_btn.clicked.connect(self._toggle_dark_mode)
        self._update_theme_btn()
        header.addWidget(self.theme_btn)
        logout_btn = QPushButton("تسجيل خروج")
        logout_btn.setObjectName("dangerBtn")
        logout_btn.clicked.connect(self.on_logout)
        header.addWidget(logout_btn)
        main_layout.addLayout(header)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)

        if self.current_user["role"] == "cashier":
            admin_row = QHBoxLayout()
            for text, action in (
                    ("التقارير", lambda: self._open_admin_screen("التقارير", self.on_view_reports)),
                    ("إدارة المنتجات",
                     lambda: self._open_admin_screen("إدارة المنتجات", self.on_manage_products)),
                    ("الإعدادات",
                     lambda: self._open_admin_screen("الإعدادات", self.on_manage_settings)),
                    ("المستخدمين", lambda: self._open_admin_dialog(
                        "المستخدمين", lambda: UsersDialog(self.current_user, self).exec())),
                    ("كل الفواتير", lambda: self._open_admin_dialog(
                        "كل الفواتير",
                        lambda: AllInvoicesDialog(self._acting_admin(), parent=self).exec())),
                    ("الموردين", self._open_suppliers)):
                button = QPushButton(text)
                button.setObjectName("navBtn")
                button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                button.clicked.connect(lambda _=False, a=action: a())
                admin_row.addWidget(button)
            main_layout.addLayout(admin_row)

        today_stats_row = QHBoxLayout()
        self.today_stats_label = QLabel("مبيعاتي اليوم: 0.000 | عدد الفواتير: 0")
        self.today_stats_label.setObjectName("totalLabel")
        today_stats_row.addWidget(self.today_stats_label)
        today_stats_row.addStretch()
        today_stats_row.addWidget(expense_btn)
        today_stats_row.addWidget(debts_btn)
        main_layout.addLayout(today_stats_row)

        self.supplier_alert = QPushButton()
        self.supplier_alert.setStyleSheet(
            "background: #F2C14E; color: #2B2100; font-size: 15px; padding: 8px; border-radius: 8px;")
        self.supplier_alert.clicked.connect(self._open_suppliers)
        main_layout.addWidget(self.supplier_alert)
        self._refresh_supplier_alert()
        self._supplier_timer = QTimer(self)
        self._supplier_timer.timeout.connect(self._refresh_supplier_alert)
        self._supplier_timer.timeout.connect(self._supplier_popup)
        self._supplier_timer.start(60000)
        QTimer.singleShot(500, self, self._supplier_popup)

        self.scan_banner = QLabel()
        self.scan_banner.setStyleSheet(
            "background: #B3261E; color: white; font-size: 16px; font-weight: 700;"
            " padding: 10px; border-radius: 8px;")
        self.scan_banner.hide()
        main_layout.addWidget(self.scan_banner)
        self._banner_timer = QTimer(self)
        self._banner_timer.setSingleShot(True)
        self._banner_timer.timeout.connect(self.scan_banner.hide)

        body = QHBoxLayout()
        left = QVBoxLayout()
        body.addLayout(left, stretch=1)
        main_layout.addLayout(body, stretch=1)

        self.barcode_input = QLineEdit(self)
        self.barcode_input.hide()

        search_row = QHBoxLayout()
        search_row.addWidget(QLabel("بحث سريع باسم الصنف:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("اكتب اسم المنتج أو رقم الباركود...")
        self.search_input.returnPressed.connect(self._search_enter)
        self.search_input.textChanged.connect(self.handle_quick_search)
        search_row.addWidget(self.search_input, stretch=1)
        for text, action in (("فتح الدرج", self.open_drawer_manual),
                             ("إعادة طباعة", self.reprint_last_invoice)):
            btn = QPushButton(text)
            btn.setObjectName("navBtn")
            btn.clicked.connect(action)
            search_row.addWidget(btn)
        left.addLayout(search_row)
        self.search_input.setFocus()

        self.search_results_list = QListWidget()
        self.search_results_list.setMaximumHeight(160)
        self.search_results_list.itemClicked.connect(self.handle_search_result_clicked)
        self.search_results_list.hide()
        left.addWidget(self.search_results_list)

        self.tabs = QTabWidget()
        left.addWidget(self.tabs, stretch=1)

        self.discount_amount = 0

        self.cart_table = QTableWidget(0, 4)
        self.cart_table.setHorizontalHeaderLabels(["الصنف", "كمية", "سعر", "الإجمالي"])
        self.cart_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.cart_table.verticalHeader().setVisible(False)
        self.cart_table.setAlternatingRowColors(True)

        self.customer_name_input = QLineEdit()
        self.customer_name_input.setPlaceholderText("اسم الزبون (اختياري)")
        self.customer_phone_input = QLineEdit()
        self.customer_phone_input.setPlaceholderText("رقم الهاتف (اختياري)")


        self.subtotal_label = QLabel("المجموع الفرعي: 0.000")
        self.tax_label = QLabel("الضريبة (حسب كل صنف): 0.000")
        self.total_label = QLabel("الإجمالي: 0.000")
        self.total_label.setObjectName("totalLabel")

        self._cart_dialog = None
        body.addWidget(self._build_cart_panel())

    def init_shortcuts(self):
        QShortcut(QKeySequence("F1"), self, activated=self.focus_barcode_input)

        QShortcut(QKeySequence("F2"), self, activated=self.open_quick_sale_dialog)

        QShortcut(QKeySequence("F3"), self, activated=lambda: self.checkout("كاش"))

        QShortcut(QKeySequence("F4"), self, activated=lambda: self.checkout("شبكة"))

        QShortcut(QKeySequence("F5"), self, activated=self.show_my_invoices)

        QShortcut(QKeySequence("F6"), self, activated=self.open_drawer_manual)

        QShortcut(QKeySequence("F7"), self, activated=self.open_return_invoice_dialog)

        QShortcut(QKeySequence("F8"), self, activated=self.hold_invoice)
        QShortcut(QKeySequence("F9"), self, activated=self.resume_invoice)

        QShortcut(QKeySequence("F10"), self, activated=self.reprint_last_invoice)

        QShortcut(QKeySequence("F11"), self, activated=self.show_shortcuts_help)

        QShortcut(QKeySequence("Escape"), self, activated=self.clear_cart)

    def show_shortcuts_help(self):
        shortcuts = [
            ("F1",  "بحث",              "نقّل المؤشر لخانة البحث (المسح بالماسح بيشتغل من أي مكان)"),
            ("F2",  "بيع يدوي",         "افتح نافذة اختيار المنتج يدوياً بدون باركود"),
            ("F3",  "دفع كاش ",       "أتمّ الفاتورة الحالية بالدفع كاش"),
            ("F4",  "دفع فيزا ",      "أتمّ الفاتورة الحالية بالدفع عبر كرت/شبكة"),
            ("F5",  "مبيعات اليوم",     "شوف كل الفواتير اللي تمّت خلال هاليوم"),
            ("F6",  "فتح الدرج",        "افتح درج الكاش يدوياً بدون عملية بيع"),
            ("F7",  "مرتجع",            "ابحث عن فاتورة قديمة وافتح نافذة الاسترجاع"),
            ("F10", "إعادة طباعة",      "اطبع نسخة ثانية من آخر فاتورة"),
            ("F11", "الاختصارات ",    "افتح هاي الشاشة — قائمة كل الاختصارات"),
            ("ESC", "مسح الفاتورة ",  "فرّغ السلة الحالية وابدأ فاتورة جديدة"),
        ]
        highlight_keys = {"F3", "F4"}

        dlg = QDialog(self)
        dlg.setWindowTitle("اختصارات لوحة المفاتيح")
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        dlg.setMinimumWidth(580)
        layout = QVBoxLayout(dlg)
        layout.setSpacing(6)

        title = QLabel("اختصارات لوحة المفاتيح — اضغط الزر لتنفيذه مباشرة")
        title.setObjectName("titleLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        table = QTableWidget(len(shortcuts), 3)
        table.setHorizontalHeaderLabels(["الزر", "الوظيفة", "الشرح"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        table.setAlternatingRowColors(True)

        for row, (key, name, desc) in enumerate(shortcuts):
            key_item  = QTableWidgetItem(f"  {key}  ")
            name_item = QTableWidgetItem(name)
            desc_item = QTableWidgetItem(desc)
            key_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if key in highlight_keys:
                for item in (key_item, name_item, desc_item):
                    item.setBackground(QColor("#1a3a1a"))
                    item.setForeground(QColor("#7fff7f"))
            table.setItem(row, 0, key_item)
            table.setItem(row, 1, name_item)
            table.setItem(row, 2, desc_item)

        table.resizeRowsToContents()
        layout.addWidget(table)

        note = QLabel("الأزرار الخضراء هي الأكثر استخداماً خلال البيع اليومي.")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(note)

        close_btn = QPushButton("حسناً، فهمت ")
        close_btn.clicked.connect(dlg.accept)
        layout.addWidget(close_btn)

        dlg.exec()
