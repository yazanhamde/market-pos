import re

DEFAULT_FORMAT = "2?IIIIIWWWWWC"


def validate_format(fmt):
    return bool(re.fullmatch(r"[0-9?IW]+C?", fmt)
                and re.fullmatch(r"[^I]*I+[^I]*", fmt)
                and re.fullmatch(r"[^W]*W+[^W]*", fmt)
                and re.search(r"^[0-9]", fmt))


def check_digit(body):
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return str(-total % 10)


def parse_scale(code, fmt):
    if not validate_format(fmt) or len(code) != len(fmt) or not re.fullmatch(r"[0-9]+", code):
        return None
    if any(f.isdigit() and f != c for f, c in zip(fmt, code)):
        return None
    if fmt.endswith("C") and check_digit(code[:-1]) != code[-1]:
        raise ValueError("خانة التحقق غلط، أعد المسح")
    pick = lambda key: "".join(c for f, c in zip(fmt, code) if f == key)
    return pick("I"), int(pick("W"))
