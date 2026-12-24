from PySide6.QtCore import QByteArray, QEvent, QObject, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap, QPalette
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QPushButton, QTabWidget

PATHS = {'search': '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>', 'trash': '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>', 'plus': '<path d="M12 5v14M5 12h14"/>', 'edit': '<path d="M4 20h4L19 9l-4-4L4 16z"/>', 'x': '<path d="M6 6l12 12M18 6 6 18"/>', 'check': '<path d="m5 13 4 4L19 7"/>', 'back': '<path d="M9 7 4 12l5 5M4 12h16"/>', 'export': '<path d="M12 15V4M8 8l4-4 4 4M5 15v5h14v-5"/>', 'file': '<path d="M6 3h9l4 4v14H6zM9 11h6M9 15h6"/>', 'box': '<path d="m4 8 8-4 8 4v9l-8 4-8-4zM4 8l8 4 8-4M12 12v9"/>', 'chart': '<path d="M5 20V10M12 20V4M19 20v-7"/>', 'users': '<circle cx="9" cy="8" r="4"/><path d="M2 21c1-8 13-8 14 0M17 5a3 3 0 0 1 0 6M18 14c3 1 4 3 4 7"/>', 'gear': '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/>', 'truck': '<path d="M3 6h11v11H3zM14 10h4l3 3v4h-7"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="18" r="2"/>', 'cash': '<path d="M3 6h18v12H3z"/><circle cx="12" cy="12" r="3"/>', 'card': '<path d="M3 5h18v14H3zM3 10h18M7 15h4"/>', 'moon': '<path d="M20 14A8 8 0 1 1 10 4a7 7 0 0 0 10 10z"/>', 'sun': '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1 1M18 18l1 1M19 5l-1 1M6 18l-1 1"/>', 'refresh': '<path d="M20 11a8 8 0 1 0-2 6M20 4v7h-7"/>', 'printer': '<path d="M7 9V3h10v6M7 17H4V9h16v8h-3M7 14h10v7H7z"/>', 'pause': '<path d="M9 5v14M15 5v14"/>', 'play': '<path d="m7 5 12 7-12 7z"/>', 'tag': '<path d="M3 3h8l10 10-8 8L3 11zM7 7h1"/>', 'cart': '<path d="M3 4h3l2 11h10l3-8H7"/><circle cx="9" cy="20" r="1"/><circle cx="17" cy="20" r="1"/>'}
KEYWORDS = [('حذف', 'trash'),
    ('مسح', 'trash'),
    ('إلغاء', 'x'),
    ('إغلاق', 'x'),
    ('بحث', 'search'),
    ('تصدير', 'export'),
    ('طباعة', 'printer'),
    ('إعادة', 'refresh'),
    ('تحديث', 'refresh'),
    ('رجوع', 'back'),
    ('مرتجع', 'back'),
    ('مورد', 'truck'),
    ('الموردين', 'truck'),
    ('مستخدم', 'users'),
    ('الإعدادات', 'gear'),
    ('خيارات', 'gear'),
    ('فواتير', 'file'),
    ('الفواتير', 'file'),
    ('التقارير', 'chart'),
    ('ربح', 'chart'),
    ('تقرير', 'chart'),
    ('مخزون', 'box'),
    ('المخزون', 'box'),
    ('المنتجات', 'box'),
    ('كاش', 'cash'),
    ('الدرج', 'cash'),
    ('المصاريف', 'cash'),
    ('المالية', 'cash'),
    ('شبكة', 'card'),
    ('الدفع', 'card'),
    ('سداد', 'cash'),
    ('الديون', 'file'),
    ('دين', 'file'),
    ('خصم', 'tag'),
    ('باركود', 'tag'),
    ('تعليق', 'pause'),
    ('المعلقة', 'play'),
    ('داكن', 'moon'),
    ('الليلي', 'moon'),
    ('فاتح', 'sun'),
    ('تعديل', 'edit'),
    ('إضافة', 'plus'),
    ('جديد', 'plus'),
    ('حفظ', 'check'),
    ('وصل', 'check'),
    ('تحديد', 'check'),
    ('اختيار', 'check'),
    ('المبيعات', 'cart'),
    ('السجل', 'file')]


def pixmap(name, color, size=48):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
           f'{PATHS[name]}</svg>')
    image = QPixmap(size, size)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    return image


def icon_name(text):
    return next((icon for word, icon in KEYWORDS if word in text), None)


class _Icons(QObject):
    def eventFilter(self, w, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.PaletteChange, QEvent.Type.UpdateRequest):
            if isinstance(w, QPushButton) and w.objectName() != "productBtn":
                name = icon_name(w.text())
                color = w.palette().color(QPalette.ColorRole.ButtonText).name()
                key = f"{name}{color}"
                if name and w.property("iconKey") != key:
                    w.setProperty("iconKey", key)
                    w.setIcon(QIcon(pixmap(name, color)))
            elif isinstance(w, QTabWidget):
                color = w.palette().color(QPalette.ColorRole.WindowText).name()
                for i in range(w.count()):
                    name = icon_name(w.tabText(i))
                    if name and w.property("iconKey") != color + str(w.count()):
                        w.setTabIcon(i, QIcon(pixmap(name, color)))
                w.setProperty("iconKey", color + str(w.count()))
        return False


def install_icons(app):
    app._icons = _Icons(app)
    app.installEventFilter(app._icons)
