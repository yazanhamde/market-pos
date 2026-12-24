from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                              QLineEdit, QFormLayout, QMessageBox, QFrame, QComboBox, QSpinBox, QFileDialog)
from PySide6.QtCore import Qt

from ui.widgets import SmartDoubleSpinBox

from utils.scale import validate_format, DEFAULT_FORMAT
from database.data_access import get_setting, set_setting
from utils.printer import list_windows_printers
from utils.app_info import DISPLAY_NAME
from utils import backup


class SettingsScreen(QWidget):
    def __init__(self, current_user, on_back, on_restored=None):
        super().__init__()
        self.on_restored = on_restored
        self.current_user = current_user
        self.on_back = on_back
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.init_ui()
        self.load_settings()

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)

        header = QHBoxLayout()
        title = QLabel("إعدادات النظام")
        title.setObjectName("titleLabel")
        header.addWidget(title)
        header.addStretch()
        back_btn = QPushButton("رجوع")
        back_btn.clicked.connect(self.on_back)
        header.addWidget(back_btn)
        outer.addLayout(header)

        card = QFrame()
        card.setObjectName("card")
        card.setStyleSheet("QLabel, QLineEdit, QComboBox, QAbstractSpinBox, QPushButton { font-size: 19px; }"
                           "QLineEdit, QComboBox, QAbstractSpinBox, QPushButton { min-height: 30px; }")
        form = QFormLayout(card)
        form.setContentsMargins(48, 20, 48, 20)
        form.setSpacing(12)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self.store_name_input = QLineEdit()
        form.addRow("اسم المحل (يظهر على الفاتورة):", self.store_name_input)

        self.tax_input = SmartDoubleSpinBox()
        self.tax_input.setRange(0, 100)
        self.tax_input.setSuffix(" %")
        form.addRow("نسبة ضريبة افتراضية (لمنتج جديد فقط):", self.tax_input)

        self.footer_input = QLineEdit()
        form.addRow("رسالة تذييل الفاتورة:", self.footer_input)

        printer_row = QHBoxLayout()
        self.printer_name_combo = QComboBox()
        self.printer_name_combo.setEditable(True)
        self.printer_name_combo.setMinimumWidth(260)
        printer_row.addWidget(self.printer_name_combo)
        refresh_printers_btn = QPushButton("تحديث القائمة")
        refresh_printers_btn.clicked.connect(self.refresh_printer_list)
        printer_row.addWidget(refresh_printers_btn)
        form.addRow("طابعة وندوز (الأشيع - طابعة USB مركّبة بوندوز):", printer_row)

        self.printer_status_label = QLabel()
        self.printer_status_label.setWordWrap(True)
        self.printer_status_label.setStyleSheet("color: #b45309;")
        self.printer_status_label.hide()
        form.addRow(self.printer_status_label)

        self.printer_port_input = QLineEdit()
        self.printer_port_input.setPlaceholderText("مثال: COM3 (بس لو الطابعة Serial حقيقية - نادر)")
        form.addRow("بورت الطابعة (Serial - اختياري):", self.printer_port_input)

        test_print_btn = QPushButton("طباعة تجريبية")
        test_print_btn.clicked.connect(self.handle_test_print)
        form.addRow(test_print_btn)

        note = QLabel(
            "ℹ اختاري اسم الطابعة متل ما ظاهر بوندوز (لوحة التحكم ← الأجهزة والطابعات) - هاي الطريقة\n"
            "الصح لأغلب طابعات الفواتير USB ومش محتاجة رقم بورت إطلاقاً.\n"
            "خانة البورت (COM) استخدميها بس لو الطابعة توصيلها Serial حقيقي، وهاي حالة نادرة.\n"
            "لو الاثنتين فاضيين، البرنامج بيشتغل بوضع محاكاة (بيسجل الفاتورة بس ما بيطبعها فعلياً).")
        note.setWordWrap(True)
        form.addRow(note)

        time_offset_row = QHBoxLayout()
        self.time_offset_spin = QSpinBox()
        self.time_offset_spin.setRange(-720, 720)
        self.time_offset_spin.setSuffix(" دقيقة")
        self.time_offset_spin.setSpecialValueText("0 - بدون تعديل")
        self.time_offset_spin.setToolTip("انحراف الدقائق عن UTC+3 | استخدم فقط لتصحيح انحراف بسيط (اقل 60 دقيقة) | اكبر من ذلك يعني مشكلة بالمنطقة الزمنية")
        time_offset_row.addWidget(self.time_offset_spin)
        time_offset_label = QLabel("للطوارئ فقط: لو ساعة الجهاز غلط بدقائق معدودة")
        time_offset_label.setStyleSheet("color: #b45309; font-size: 11px;")
        time_offset_row.addWidget(time_offset_label)
        form.addRow("تعديل انحراف الوقت (دقائق):", time_offset_row)

        self.scale_input = QLineEdit()
        self.scale_input.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.scale_input.setToolTip("رقم=ثابت  ?=أي خانة  I=الصنف  W=الوزن بالغرام  C=تحقق (اختياري بالآخر)")
        form.addRow("صيغة باركود الميزان:", self.scale_input)

        backup_row = QHBoxLayout()
        self.backup_dir_input = QLineEdit()
        self.backup_dir_input.setPlaceholderText("مجلد على فلاشة أو قرص ثاني (اختياري)")
        backup_row.addWidget(self.backup_dir_input)
        browse_btn = QPushButton("اختيار")
        browse_btn.clicked.connect(self.browse_backup_dir)
        backup_row.addWidget(browse_btn)
        form.addRow("مجلد النسخ الخارجي:", backup_row)

        actions = QHBoxLayout()
        now_btn = QPushButton("نسخ الآن")
        now_btn.clicked.connect(self.handle_backup_now)
        actions.addWidget(now_btn)
        restore_btn = QPushButton("استرجاع نسخة...")
        restore_btn.setObjectName("dangerBtn")
        restore_btn.clicked.connect(self.handle_restore)
        actions.addWidget(restore_btn)
        form.addRow("النسخ الاحتياطي:", actions)

        self.backup_status_label = QLabel()
        self.backup_status_label.setWordWrap(True)
        form.addRow(self.backup_status_label)

        save_btn = QPushButton("حفظ الإعدادات")
        save_btn.setObjectName("successBtn")
        save_btn.clicked.connect(self.handle_save)
        form.addRow(save_btn)

        outer.addWidget(card, stretch=1)

    def load_settings(self):
        self.store_name_input.setText(get_setting("store_name", DISPLAY_NAME))
        try:
            self.tax_input.setValue(float(get_setting("tax_percent", "16")))
        except ValueError:
            self.tax_input.setValue(16)
        self.footer_input.setText(get_setting("receipt_footer", "شكراً لزيارتكم"))
        self.printer_port_input.setText(get_setting("printer_port", ""))
        try:
            self.time_offset_spin.setValue(int(get_setting("time_offset_minutes", "0")))
        except ValueError:
            self.time_offset_spin.setValue(0)
        self.scale_input.setText(get_setting("scale_format", DEFAULT_FORMAT))
        self.backup_dir_input.setText(get_setting("backup_external_dir", ""))
        self._show_backup_status()
        self.refresh_printer_list()
        saved_printer = get_setting("printer_name", "")
        if saved_printer:
            idx = self.printer_name_combo.findText(saved_printer)
            if idx >= 0:
                self.printer_name_combo.setCurrentIndex(idx)
            else:
                self.printer_name_combo.setEditText(saved_printer)

    def refresh_printer_list(self):
        current = self.printer_name_combo.currentText()
        self.printer_name_combo.clear()
        self.printer_name_combo.addItem("")
        printers = list_windows_printers()
        self.printer_name_combo.addItems(printers)
        if current:
            self.printer_name_combo.setEditText(current)
        self.printer_status_label.setText(
            "" if printers else
            "ما لقينا طابعات وندوز. تأكد إن الطابعة مركّبة، أو اكتب اسمها يدوياً بالخانة.")
        self.printer_status_label.setVisible(not printers)

    def handle_save(self):
        store_name = self.store_name_input.text().strip()
        if not store_name:
            QMessageBox.warning(self, "تنبيه", "اسم المحل ما ممكن يكون فاضي")
            return

        scale_format = self.scale_input.text().strip().upper()
        if not validate_format(scale_format):
            QMessageBox.warning(self, "تنبيه", "صيغة الميزان غلط. مثال: " + DEFAULT_FORMAT)
            return

        offset_minutes = self.time_offset_spin.value()
        if abs(offset_minutes) > 60:
            msg_text = "انحراف " + str(offset_minutes) + " دقيقة - كبير جداً!\nالمقبول: -60 الى +60 دقيقة.\nهل تريد المتابعة؟"
            reply = QMessageBox.warning(
                self, "تحذير - انحراف كبير", msg_text,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        set_setting("backup_external_dir", self.backup_dir_input.text().strip())
        set_setting("scale_format", scale_format)
        set_setting("store_name", store_name)
        set_setting("tax_percent", str(self.tax_input.value()))
        set_setting("receipt_footer", self.footer_input.text().strip())
        set_setting("printer_port", self.printer_port_input.text().strip())
        set_setting("printer_name", self.printer_name_combo.currentText().strip())
        set_setting("time_offset_minutes", str(offset_minutes))

        QMessageBox.information(self, "تم", "تم حفظ الإعدادات بنجاح - فعّالة فوراً بدون ما تحتاجي تسكري البرنامج")

    def handle_test_print(self):
        from utils.printer import print_raw_text
        printer_name = self.printer_name_combo.currentText().strip()
        printer_port = self.printer_port_input.text().strip()
        sample = f"=== {DISPLAY_NAME} ===\nطباعة تجريبية\nلو وصلتك هاي الورقة، الطابعة شغالة تمام \n"
        ok, msg = print_raw_text(sample, printer_port=printer_port or None, printer_name=printer_name or None)
        if ok:
            QMessageBox.information(self, "نتيجة الطباعة التجريبية", msg)
        else:
            QMessageBox.warning(self, "فشلت الطباعة التجريبية", msg)

    def _show_backup_status(self):
        error = get_setting("backup_error", "")
        self.backup_status_label.setText(
            error or f"آخر نسخة: {get_setting('last_backup', '') or 'لا يوجد'}")
        self.backup_status_label.setStyleSheet("color: #B3261E;" if error else "")

    def browse_backup_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "مجلد النسخ الخارجي", self.backup_dir_input.text())
        if folder:
            self.backup_dir_input.setText(folder)

    def handle_backup_now(self):
        set_setting("backup_external_dir", self.backup_dir_input.text().strip())
        ok, error = backup.backup_now()
        self._show_backup_status()
        if ok:
            QMessageBox.information(self, "النسخ الاحتياطي", "تمت النسخة بنجاح")
        else:
            QMessageBox.warning(self, "النسخ الاحتياطي", error)

    def handle_restore(self):
        path, _ = QFileDialog.getOpenFileName(self, "اختر نسخة", backup.BACKUP_DIR, "Database (*.db)")
        if not path:
            return
        answer = QMessageBox.question(
            self, "تأكيد الاسترجاع",
            f"كل البيانات الحالية بتنستبدل ببيانات النسخة:\n{path}\n"
            "أي فواتير بعد تاريخ النسخة ما رح تظهر. متأكد؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            safety = backup.restore_backup(path, self.current_user["full_name"])
        except Exception as e:
            QMessageBox.warning(self, "فشل الاسترجاع", f"ما تغيّر شي.\n{e}")
            return
        QMessageBox.information(self, "تم", f"تم الاسترجاع. نسخة الوضع السابق:\n{safety}")
        if self.on_restored:
            self.on_restored()
