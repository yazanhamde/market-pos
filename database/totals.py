def invoice_totals(items, discount_amount=0):
    subtotal = round(sum(i["line_total"] for i in items), 3)
    ratio = discount_amount / subtotal if subtotal > 0 else 0
    line_taxes = [round(i["line_total"] * (1 - ratio) * ((i.get("tax_percent", 0) or 0) / 100), 3)
                  for i in items]
    tax = round(sum(line_taxes), 3)
    return subtotal, tax, round(subtotal - discount_amount + tax, 3), line_taxes
