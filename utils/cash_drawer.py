ESC_POS_OPEN_DRAWER = b"\x1b\x70\x00\x19\xfa\x1b\x70\x01\x19\xfa"
last_error = ""

DRAWER_PORT = None


def open_cash_drawer(printer_port=None, printer_name=None):
    global last_error
    last_error = "ما في طابعة مختارة بالإعدادات"
    name = printer_name
    port = printer_port or DRAWER_PORT

    if name:
        try:
            from utils.printer import _print_via_windows_spooler
            _print_via_windows_spooler(name, ESC_POS_OPEN_DRAWER)
            return True
        except Exception as e:
            last_error = f"الطابعة '{name}': {e}"
            print(f"فشل فتح درج الكاش عبر الطابعة '{name}': {e}")

    if port:
        try:
            import serial
            with serial.Serial(port, baudrate=9600, timeout=1) as ser:
                ser.write(ESC_POS_OPEN_DRAWER)
            return True
        except Exception as e:
            last_error = f"البورت {port}: {e}"
            print(f"فشل فتح درج الكاش عبر البورت {port}: {e}")
            return False

    print("[محاكاة] فتح درج الكاش — لسا ما تم ربط طابعة/بورت حقيقي.")
    return False
