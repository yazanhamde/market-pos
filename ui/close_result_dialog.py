from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ui.style import is_dark


class CloseResultDialog(QDialog):
    def __init__(self, result, parent=None):
        super().__init__(parent)
        self.setWindowTitle("نتيجة الإقفال")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setFixedWidth(420)

        dark = is_dark()
        card, border, muted = (("#1d2638", "#38445c", "#9aa5bd") if dark
                               else ("#FFFFFF", "#DDE3EE", "#5B6478"))

        diff = result["difference"]
        if abs(diff) <= 0.01:
            diff = 0.0
            mark, status, hint = "✓", "الصندوق مطابق", "لا يوجد فرق بالكاش"
            fg, bg = ("#7ddc9a", "#1e3d2a") if dark else ("#15803D", "#DCFCE7")
        else:
            mark, hint = "!", "يوجد فرق بالكاش، الرجاء المراجعة"
            if diff < 0:
                status = f"عجز {abs(diff):.3f}"
                fg, bg = ("#ff9d9d", "#43222a") if dark else ("#B91C1C", "#FDECEC")
            else:
                status = f"زيادة {diff:.3f}"
                fg, bg = ("#f2cf66", "#3d3315") if dark else ("#856404", "#FEF6DC")

        self.setStyleSheet(f"""
            QFrame#banner {{ background: {bg}; border-radius: 16px; }}
            QFrame#banner QLabel {{ color: {fg}; }}
            QLabel#mark {{ font-size: 30px; font-weight: 800; }}
            QLabel#status {{ font-size: 24px; font-weight: 800; }}
            QFrame#section {{ background: {card}; border: 1px solid {border}; border-radius: 14px; }}
            QLabel#heading {{ font-size: 15px; font-weight: 700; }}
            QLabel#muted {{ color: {muted}; font-size: 13px; }}
            QLabel#value {{ font-size: 16px; font-weight: 700; }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        banner = QFrame()
        banner.setObjectName("banner")
        box = QVBoxLayout(banner)
        box.setContentsMargins(16, 14, 16, 16)
        box.setSpacing(2)
        for text, name in ((mark, "mark"), (status, "status"), (hint, "")):
            label = QLabel(text)
            label.setObjectName(name)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.addWidget(label)
        root.addWidget(banner)

        root.addWidget(self._section("الكاش", [
            ("منه تسديد ديون", result["debt_cash"]),
            ("مصاريف من الدرج", result["expenses_total"]),
            ("دفعات موردين من الدرج", result["supplier_cash"]),
            ("مرتجعات فواتير سابقة", result["refund_cash"]),
            ("الكاش المتوقع", result["expected"]),
            ("الكاش الفعلي", result["actual"]),
            ("الفرق", diff),
        ]))
        root.addWidget(self._section("الشبكة", [
            ("إجمالي مدفوعات الشبكة", result["network_total"]),
        ], note="للعرض والتسجيل فقط، بدون حساب فرق"))

        done = QPushButton("تم")
        done.setDefault(True)
        done.setMinimumHeight(46)
        done.clicked.connect(self.accept)
        root.addWidget(done)

    def _section(self, title, rows, note=None):
        frame = QFrame()
        frame.setObjectName("section")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        heading = QLabel(title)
        heading.setObjectName("heading")
        layout.addWidget(heading)

        for text, amount in rows:
            row = QHBoxLayout()
            name = QLabel(text)
            name.setObjectName("muted")
            value = QLabel(f"\u200e{amount:.3f}")
            value.setObjectName("value")
            row.addWidget(name)
            row.addStretch()
            row.addWidget(value)
            layout.addLayout(row)

        if note:
            label = QLabel(note)
            label.setObjectName("muted")
            layout.addWidget(label)
        return frame
