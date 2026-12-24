from PySide6.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                              QTableWidget,
                              QTableWidgetItem, QMessageBox, QInputDialog, QHeaderView, QComboBox, QDialog,
                              QGroupBox, QFileDialog)
from PySide6.QtCore import Qt
from datetime import timedelta
from ui.wipe_button import wipe_button
from ui.invoice_dialog import show_invoice
from ui.style import tint
from database.data_access import (get_order_with_items, get_all_orders, cancel_order)
from database.db_setup import DB_PATH, get_connection
from utils.time_utils import jordan_now


class AllInvoicesDialog(QDialog):


    def __init__(self, current_user, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.orders = []
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("كل الفواتير — النظام الكامل")
        self.resize(950, 620)
        self._build_ui()
        self._load_orders()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        filter_box = QGroupBox("فلترة")
        filter_layout = QHBoxLayout(filter_box)

        filter_layout.addWidget(QLabel("الفترة:"))
        self.period_combo = QComboBox()
        self.period_combo.addItems([
            "الكل", "اليوم", "آخر 7 أيام", "آخر 30 يوم",
            "هذا الشهر", "هذه السنة", "سنة محددة"
        ])
        self.period_combo.currentTextChanged.connect(self._on_period_changed)
        filter_layout.addWidget(self.period_combo)

        self.year_combo = QComboBox()
        _this_year = jordan_now().date().year
        self.year_combo.addItems([str(y) for y in range(_this_year, 2009, -1)])
        self.year_combo.setVisible(False)
        filter_layout.addWidget(self.year_combo)

        filter_layout.addWidget(QLabel("الحالة:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["الكل", "مكتملة", "مرتجعة", "ملغاة"])
        filter_layout.addWidget(self.status_combo)

        search_btn = QPushButton("بحث")
        search_btn.clicked.connect(self._load_orders)
        filter_layout.addWidget(search_btn)

        reset_btn = QPushButton("إعادة تعيين")
        reset_btn.clicked.connect(self._reset_filter)
        filter_layout.addWidget(reset_btn)

        layout.addWidget(filter_box)

        self.debug_label = QLabel("")
        self.debug_label.setStyleSheet("color:#888; font-size:11px;")
        self.debug_label.setWordWrap(True)
        layout.addWidget(self.debug_label)

        self.summary_label = QLabel("")
        self.summary_label.setObjectName("totalLabel")
        layout.addWidget(self.summary_label)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "رقم الفاتورة", "التاريخ والوقت", "الكاشير", "الزبون",
            "الإجمالي", "طريقة الدفع", "الحالة", "المدير", "السبب"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.MultiSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._update_selection_label)
        layout.addWidget(self.table)

        select_row = QHBoxLayout()
        self.selection_label = QLabel("لا يوجد تحديد")
        self.selection_label.setObjectName("totalLabel")
        select_row.addWidget(self.selection_label)
        select_row.addStretch()
        select_all_btn = QPushButton("تحديد الكل")
        select_all_btn.clicked.connect(self.table.selectAll)
        select_row.addWidget(select_all_btn)
        deselect_all_btn = QPushButton("إلغاء التحديد")
        deselect_all_btn.clicked.connect(self.table.clearSelection)
        select_row.addWidget(deselect_all_btn)
        layout.addLayout(select_row)

        btn_row = QHBoxLayout()

        view_btn = QPushButton("عرض التفاصيل")
        view_btn.clicked.connect(self._view_details)
        btn_row.addWidget(view_btn)

        export_btn = QPushButton("تصدير Excel")
        export_btn.clicked.connect(self._export_excel)
        btn_row.addWidget(export_btn)

        btn_row.addStretch()

        btn_row.addWidget(wipe_button(
            self, "مسح كل شي", "all",
            "رح تنمسح المبيعات والتقارير والمنتجات كلها. بيضل المستخدمين والإعدادات.",
            self.current_user, self._load_orders))

        cancel_btn = QPushButton("إلغاء المحدد")
        cancel_btn.setObjectName("dangerBtn")
        cancel_btn.clicked.connect(self._cancel_selected)
        btn_row.addWidget(cancel_btn)

        close_btn = QPushButton("إغلاق")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        layout.addLayout(btn_row)

    def _on_period_changed(self, text):
        self.year_combo.setVisible(text == "سنة محددة")

    def _load_orders(self):
        period = self.period_combo.currentText()
        today = jordan_now().date()
        date_from = None
        date_to = None
        if period == "اليوم":
            date_from = date_to = today.strftime("%Y-%m-%d")
        elif period == "آخر 7 أيام":
            date_from = (today - timedelta(days=6)).strftime("%Y-%m-%d")
            date_to = today.strftime("%Y-%m-%d")
        elif period == "آخر 30 يوم":
            date_from = (today - timedelta(days=29)).strftime("%Y-%m-%d")
            date_to = today.strftime("%Y-%m-%d")
        elif period == "هذا الشهر":
            date_from = today.replace(day=1).strftime("%Y-%m-%d")
            date_to = today.strftime("%Y-%m-%d")
        elif period == "هذه السنة":
            date_from = today.replace(month=1, day=1).strftime("%Y-%m-%d")
            date_to = today.strftime("%Y-%m-%d")
        elif period == "سنة محددة":
            year = int(self.year_combo.currentText())
            date_from = f"{year}-01-01"
            date_to = f"{year}-12-31"

        status = self.status_combo.currentText()
        self.orders = get_all_orders(date_from=date_from, date_to=date_to,
                                     status_filter=status)

        try:
            conn = get_connection()
            total_in_db = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            first_last = conn.execute(
                "SELECT MIN(created_at), MAX(created_at) FROM orders"
            ).fetchone()
            conn.close()
            if total_in_db == 0:
                self.debug_label.setText(
                    f"قاعدة البيانات المستخدمة: {DB_PATH} — جدول orders فاضي كلياً (0 فاتورة)."
                )
            else:
                self.debug_label.setText(
                    f"قاعدة البيانات: {DB_PATH} | إجمالي الفواتير بالجدول (بدون فلتر): {total_in_db} "
                    f"| من {first_last[0]} إلى {first_last[1]}"
                )
        except Exception as e:
            self.debug_label.setText(f"خطأ بقراءة قاعدة البيانات: {e}")

        self._fill_table()

    def _reset_filter(self):
        self.period_combo.setCurrentIndex(0)
        self.year_combo.setVisible(False)
        self.status_combo.setCurrentIndex(0)
        self._load_orders()

    def _fill_table(self):
        self.table.setRowCount(len(self.orders))
        total_amount = 0
        for i, o in enumerate(self.orders):
            self.table.setItem(i, 0, QTableWidgetItem(o["order_number"] or ""))
            self.table.setItem(i, 1, QTableWidgetItem(o["created_at"] or ""))
            self.table.setItem(i, 2, QTableWidgetItem(o.get("cashier_name") or ""))
            cust = o.get("customer_name") or "-"
            self.table.setItem(i, 3, QTableWidgetItem(cust))
            self.table.setItem(i, 4, QTableWidgetItem(f"{o['total_amount']:.3f}"))
            self.table.setItem(i, 5, QTableWidgetItem(o.get("payment_method") or ""))
            status_item = QTableWidgetItem(o["status"])
            if o["status"] == "مكتملة":
                status_item.setForeground(tint("#155724"))
            elif o["status"] == "مرتجعة":
                status_item.setForeground(tint("#856404"))
            elif o["status"] == "ملغاة":
                status_item.setForeground(tint("#721c24"))
            self.table.setItem(i, 6, status_item)
            self.table.setItem(i, 7, QTableWidgetItem(o.get("actor_name") or ""))
            self.table.setItem(i, 8, QTableWidgetItem(o.get("reason") or ""))
            if o["status"] == "مكتملة":
                total_amount += o["total_amount"]

        self.summary_label.setText(
            f"إجمالي الفواتير: {len(self.orders)} | "
            f"إجمالي المبيعات المكتملة: {total_amount:.3f}"
        )

    def _view_details(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.orders):
            QMessageBox.information(self, "تنبيه", "اختر فاتورة أولاً")
            return
        order = get_order_with_items(self.orders[row]["id"])
        if not order:
            return
        show_invoice(self, order)

    def _update_selection_label(self):
        selected_rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()))
        count = len(selected_rows)
        if count == 0:
            self.selection_label.setText("لا يوجد تحديد")
        else:
            total = sum(self.orders[r]["total_amount"] for r in selected_rows if r < len(self.orders))
            self.selection_label.setText(f"محدد: {count} فاتورة | إجمالي المحدد: {total:.3f}")

    def _cancel_selected(self):
        selected_rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()))
        if not selected_rows:
            QMessageBox.information(self, "تنبيه", "اختر فاتورة أو أكثر أولاً")
            return
        selected = [self.orders[r] for r in selected_rows if r < len(self.orders)]
        count = len(selected)
        lines = "\n".join(f"  • {o['order_number']} ({o['total_amount']:.3f})" for o in selected[:10])
        if count > 10:
            lines += f"\n  ... و{count - 10} فواتير أخرى"
        reason, ok = QInputDialog.getText(
            self, f"إلغاء {count} فاتورة",
            f"{lines}\nالإجمالي: {sum(o['total_amount'] for o in selected):.3f}\n\nسبب الإلغاء:")
        if not ok:
            return
        if not reason.strip():
            QMessageBox.warning(self, "تنبيه", "لازم تكتب سبب الإلغاء")
            return

        failed = []
        for o in selected:
            success, err = cancel_order(o["id"], self.current_user["id"], reason)
            if not success:
                failed.append(f"{o['order_number']}: {err}")

        if failed:
            QMessageBox.warning(self, "تحذير",
                                f"انلغى {count - len(failed)} من {count}. ما انلغى:\n" + "\n".join(failed))
        else:
            QMessageBox.information(self, "تم", f"تم إلغاء {count} فاتورة")
        self._load_orders()

    def _export_excel(self):
        if not self.orders:
            QMessageBox.information(self, "تنبيه", "لا توجد فواتير للتصدير")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "حفظ ملف Excel",
            f"كل_الفواتير_{jordan_now().strftime('%Y-%m-%d')}.xlsx",
            "Excel Files (*.xlsx)"
        )
        if not filepath:
            return
        from utils.excel_export import export_rows_to_excel
        headers = ["رقم الفاتورة", "التاريخ", "الكاشير", "الزبون",
                   "الإجمالي", "طريقة الدفع", "الخصم", "الضريبة", "الحالة", "المدير", "السبب"]
        rows = [
            (
                o["order_number"], o["created_at"], o.get("cashier_name", ""),
                o.get("customer_name") or "-", o["total_amount"],
                o.get("payment_method", ""), o.get("discount_amount", 0),
                o.get("tax_amount", 0), o["status"], o.get("actor_name") or "", o.get("reason", "")
            )
            for o in self.orders
        ]
        completed = [o for o in self.orders if o["status"] == "مكتملة"]
        summary = [
            ("إجمالي الفواتير", len(self.orders)),
            ("إجمالي المبيعات المكتملة", sum(o["total_amount"] for o in completed)),
            ("الفترة المحددة", self.period_combo.currentText()),
            ("الحالة", self.status_combo.currentText()),
        ]
        success, msg = export_rows_to_excel(filepath, "كل الفواتير", headers, rows, summary)
        if success:
            QMessageBox.information(self, "تم التصدير", msg)
        else:
            QMessageBox.warning(self, "خطأ", msg)
