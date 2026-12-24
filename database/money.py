from decimal import Decimal, ROUND_HALF_UP

MONEY_COLUMNS = {
    "base_price", "cost_price", "extra_price",
    "opening_cash", "closing_cash_expected", "closing_cash_actual", "cash_difference",
    "subtotal", "discount_amount", "tax_amount", "total_amount", "cash_paid", "card_paid",
    "amount_tendered", "change_due",
    "unit_price", "line_total", "line_discount_amount", "unit_cost", "amount",
    "total_sales", "cash_total", "network_total", "total_discount", "total_tax",
}


def to_fils(dinar):
    if dinar is None:
        return None
    return int((Decimal(str(dinar)) * 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def to_dinar(fils):
    return None if fils is None else fils / 1000


def from_row(row):
    result = dict(row)
    for key in MONEY_COLUMNS & result.keys():
        result[key] = to_dinar(result[key])
    if result.get("line_discount_type") == "fixed":
        result["line_discount_value"] = to_dinar(result["line_discount_value"])
    return result
