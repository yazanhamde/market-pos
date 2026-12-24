import os
import sys
import logging

logger = logging.getLogger("market_pos.printer")

PRINTER_PORT = os.environ.get("MARKET_POS_PRINTER_PORT") or None
PRINTER_BAUDRATE = 9600

ESC = b"\x1b"
GS  = b"\x1d"

CMD_INIT             = ESC + b"@"
CMD_CUT_PAPER        = GS  + b"V" + b"\x00"

PRINT_WIDTH_DOTS = 384
LINE_WIDTH = 32


def _line(char="-"):
    return char * LINE_WIDTH


def _center_text(text):
    pad = max(1, (LINE_WIDTH - len(text)) // 2)
    return (" " * pad) + text


def _two_columns(left, right):
    left, right = str(left), str(right)
    return left + "\t" + right


def list_windows_printers():
    if sys.platform != "win32":
        return []
    try:
        import win32print
        return [p[2] for p in win32print.EnumPrinters(
            win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        )]
    except Exception as e:
        logger.warning(f"[Printer] list_windows_printers: {e}")
        return []


def _print_via_windows_spooler(printer_name, data_bytes):
    import win32print
    hprinter = win32print.OpenPrinter(printer_name)
    try:
        hjob = win32print.StartDocPrinter(hprinter, 1, ("فاتورة", None, "RAW"))
        try:
            win32print.StartPagePrinter(hprinter)
            win32print.WritePrinter(hprinter, data_bytes)
            win32print.EndPagePrinter(hprinter)
        finally:
            win32print.EndDocPrinter(hprinter)
    finally:
        win32print.ClosePrinter(hprinter)


def build_receipt_text(order, store_name="اسم المحل", tax_percent=16, footer="شكراً لزيارتكم"):
    lines = [
        _center_text(store_name),
        _center_text(f"فاتورة رقم: \u2066{order['order_number']}\u2069"),
        _center_text(f"\u2066{order.get('created_at', '')}\u2069"),
        _line(),
        f"الكاشير: {order.get('cashier_name', '')}",
        _line(),
    ]

    for item in order["items"]:
        name  = item["product_name_snapshot"]
        qty   = item["quantity"]
        total = item["line_total"]
        lines.append(_two_columns(f"{name} x{qty}", f"{total:.3f}"))
        if item.get("options_snapshot"):
            lines.append(f"({item['options_snapshot']})")
        if item.get("line_discount_amount"):
            lines.append(f"خصم على الصنف: {item['line_discount_amount']:.3f}")
        if item.get("tax_percent"):
            lines.append(f"ضريبة {item['tax_percent']:.1f}%: {item.get('tax_amount', 0):.3f}")

    lines += [
        _line(),
        _two_columns("المجموع الفرعي:", f"{order['subtotal']:.3f}"),
    ]
    if order.get("discount_amount"):
        lines.append(_two_columns("الخصم:", f"-{order['discount_amount']:.3f}"))
    lines += [
        _two_columns("إجمالي الضريبة:", f"{order['tax_amount']:.3f}"),
        _line(),
        _two_columns("الإجمالي:", f"{order['total_amount']:.3f}"),
        _line(),
        _two_columns("طريقة الدفع:", order.get("payment_method", "")),
    ]
    if order.get("payment_method") == "كاش":
        lines.append(_two_columns("المبلغ المستلم:", f"{order.get('amount_tendered', 0):.3f}"))
        lines.append(_two_columns("الباقي:", f"{order.get('change_due', 0):.3f}"))
    lines += ["", _center_text(footer), "\n\n"]
    return "\n".join(lines)


def _render_image(text):
    from PySide6.QtCore import Qt, QRect
    from PySide6.QtGui import QImage, QPainter, QFont, QFontMetrics

    font = QFont("Tahoma")
    font.setPixelSize(22)
    metrics = QFontMetrics(font)
    wrap = int(Qt.TextFlag.TextWordWrap)

    rows = []
    for line in text.rstrip().split("\n"):
        label, _, value = line.partition("\t")
        align = Qt.AlignmentFlag.AlignHCenter if line.startswith(" ") else Qt.AlignmentFlag.AlignLeading
        width = PRINT_WIDTH_DOTS - (metrics.horizontalAdvance(value) + 12 if value else 0)
        label = label.strip()
        height = metrics.boundingRect(QRect(0, 0, width, 5000), wrap, label or " ").height()
        rows.append((label, value, align, width, height + 4))

    image = QImage(PRINT_WIDTH_DOTS, sum(r[4] for r in rows), QImage.Format.Format_Grayscale8)
    image.fill(255)
    painter = QPainter(image)
    painter.setFont(font)
    y = 0
    for label, value, align, width, height in rows:
        if label and set(label) <= {"-", "="}:
            painter.drawLine(0, y + height // 2, PRINT_WIDTH_DOTS, y + height // 2)
        else:
            painter.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            painter.drawText(QRect(PRINT_WIDTH_DOTS - width, y, width, height), int(align) | wrap, label)
            if value:
                painter.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
                painter.drawText(QRect(0, y, PRINT_WIDTH_DOTS - width, height),
                                 int(Qt.AlignmentFlag.AlignLeft), value)
        y += height
    painter.end()
    return image


def _build_escpos_bytes(text):
    image = _render_image(text)
    width_bytes = PRINT_WIDTH_DOTS // 8
    data = bytearray(CMD_INIT)
    for top in range(0, image.height(), 128):
        rows = min(128, image.height() - top)
        data += GS + b"v0\x00" + bytes([width_bytes % 256, width_bytes // 256, rows % 256, rows // 256])
        for y in range(top, top + rows):
            pixels = bytes(image.constScanLine(y))[:PRINT_WIDTH_DOTS]
            for x in range(0, PRINT_WIDTH_DOTS, 8):
                byte = 0
                for bit, pixel in enumerate(pixels[x:x + 8]):
                    if pixel < 160:
                        byte |= 0x80 >> bit
                data.append(byte)
    data += b"\n\n\n" + CMD_CUT_PAPER
    return bytes(data)


def print_raw_text(text, printer_port=None, printer_name=None):
    port = printer_port or PRINTER_PORT
    if not printer_name and not port:
        logger.info("[Printer] وضع محاكاة — لا طابعة مربوطة")
        print("[محاكاة طباعة]:")
        print(text)
        return True, "تمت الطباعة (وضع محاكاة - بدون طابعة متصلة)"

    target = printer_name or port
    try:
        payload = _build_escpos_bytes(text)
        if printer_name:
            _print_via_windows_spooler(printer_name, payload)
        else:
            import serial
            with serial.Serial(port, baudrate=PRINTER_BAUDRATE, timeout=2) as ser:
                ser.write(payload)
    except Exception as e:
        logger.error(f"[Printer] فشلت الطباعة عبر '{target}': {e}")
        return False, f"فشلت الطباعة عبر '{target}': {e}"
    logger.info(f"[Printer] طُبع عبر '{target}'")
    return True, f"تمت الطباعة عبر: {target}"


def print_receipt(order, store_name="اسم المحل", tax_percent=16,
                  footer="شكراً لزيارتكم", printer_port=None, printer_name=None):
    text = build_receipt_text(order, store_name, tax_percent, footer)
    return print_raw_text(text, printer_port, printer_name)
