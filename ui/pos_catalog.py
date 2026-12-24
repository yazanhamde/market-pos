import textwrap
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                              QScrollArea, QGridLayout, QDialog,
                              QListWidget,
                              QListWidgetItem, QSizePolicy)
from PySide6.QtCore import Qt
from utils.scale import parse_scale, DEFAULT_FORMAT
from database.data_access import (get_categories, get_products_by_category,
                                   get_setting, get_product_by_barcode,
                                   get_product_stock_status, search_products_by_name)

STOCK_BTN_COLORS = {
    "green": "#d4edda",
    "yellow": "#fff3cd",
    "red": "#f8d7da",
}


class PosCatalogMixin:
    def load_categories(self):
        self.tabs.clear()
        categories = [c for c in get_categories() if c["name"] != "__quick_sale__"]
        if not categories:
            empty_label = QLabel("لا يوجد فئات منتجات بعد.\nالرجاء إضافتها من شاشة إدارة المنتجات.")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabs.addTab(empty_label, "تنبيه")
            return

        for cat in categories:
            tab = QWidget()
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            inner = QWidget()
            grid = QGridLayout(inner)
            grid.setSpacing(12)
            grid.setAlignment(Qt.AlignmentFlag.AlignTop)
            for c in range(4):
                grid.setColumnStretch(c, 1)

            products = get_products_by_category(cat["id"])
            row, col = 0, 0
            for p in products:
                status = get_product_stock_status(p)
                name = textwrap.fill(p['name'], width=18, max_lines=3, placeholder=" …")
                label = f"{name}\n{p['base_price']:.3f}"
                if status == "red":
                    label += "\nنافذ"
                elif status == "yellow":
                    label += f"\nباقي {p['quantity']:g}"
                btn = QPushButton(label)
                btn.setObjectName("productBtn")
                btn.setProperty("stock", status)
                btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                btn.setToolTip(p['name'])
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda checked, prod=p: self.add_to_cart(prod))
                grid.addWidget(btn, row, col)
                col += 1
                if col >= 4:
                    col = 0
                    row += 1

            scroll.setWidget(inner)
            tab_layout = QVBoxLayout(tab)
            tab_layout.addWidget(scroll)
            self.tabs.addTab(tab, cat["name"])

    def handle_quick_search(self, text):
        text = text.strip()
        if not text:
            self.search_results_list.hide()
            self.search_results_list.clear()
            return
        results = search_products_by_name(text)
        self.search_results_list.clear()
        if not results:
            item = QListWidgetItem("لا يوجد منتجات مطابقة")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.search_results_list.addItem(item)
        else:
            for p in results:
                status = get_product_stock_status(p)
                badge = {"yellow": "(قرب النفاذ) ", "red": "(نافذ) "}.get(status, "")
                item = QListWidgetItem(f"{badge} {p['name']} — {p['base_price']:.3f} ({p['category_name']})")
                item.setData(Qt.ItemDataRole.UserRole, p)
                self.search_results_list.addItem(item)
        self.search_results_list.show()

    def handle_search_result_clicked(self, item):
        product = item.data(Qt.ItemDataRole.UserRole)
        if not product:
            return
        self.add_to_cart(product)
        self.search_input.clear()
        self.search_results_list.hide()

    def focus_barcode_input(self):
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _search_enter(self):
        code = self.search_input.text().strip()
        if code.isdigit():
            self.search_input.clear()
            self.barcode_input.setText(code)
            self.handle_barcode_scan()

    def handle_barcode_scan(self):
        barcode = self.barcode_input.text().strip()
        self.barcode_input.clear()
        if not barcode:
            return
        products = get_product_by_barcode(barcode)
        self.scan_banner.hide()
        if not products:
            try:
                scale = parse_scale(barcode, get_setting("scale_format", DEFAULT_FORMAT))
            except ValueError as e:
                self._show_scan_error(f"{e}: {barcode}")
                return
            if scale:
                found = get_product_by_barcode(scale[0])
                if found and scale[1] > 0:
                    self._add_weighed(found[0], scale[1] / 1000)
                    return
            self._show_scan_error(f"باركود غير معروف: {barcode}")
            return

        if len(products) == 1:
            self.add_to_cart(products[0])
        else:
            product = self._pick_product_from_list(products, barcode)
            if product:
                self.add_to_cart(product)

    def _show_scan_error(self, text):
        self.scan_banner.setText(text)
        self.scan_banner.show()
        self._banner_timer.start(6000)
        QApplication.beep()

    def _pick_product_from_list(self, products, barcode):
        from PySide6.QtWidgets import QVBoxLayout, QListWidgetItem, QPushButton, QLabel
        dlg = QDialog(self)
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        dlg.setWindowTitle("اختر النوع")
        dlg.setMinimumWidth(320)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel(f"باركود: {barcode}\nاختر النوع المطلوب:"))
        lst = QListWidget()
        for p in products:
            item = QListWidgetItem(f"{p['name']}  —  {p['base_price']:.3f}")
            item.setData(Qt.ItemDataRole.UserRole, p)
            lst.addItem(item)
        lst.setCurrentRow(0)
        lst.itemDoubleClicked.connect(lambda: dlg.accept())
        layout.addWidget(lst)
        btn_row = QHBoxLayout()
        ok_btn = QPushButton("اختيار")
        ok_btn.setObjectName("successBtn")
        ok_btn.clicked.connect(dlg.accept)
        cancel_btn = QPushButton("إلغاء")
        cancel_btn.clicked.connect(dlg.reject)
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)
        if dlg.exec() == QDialog.DialogCode.Accepted and lst.currentItem():
            return lst.currentItem().data(Qt.ItemDataRole.UserRole)
        return None
