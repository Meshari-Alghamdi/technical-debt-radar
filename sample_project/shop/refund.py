def refund(order, address, cart, reason):
    if reason not in ("damaged", "wrong_item", "changed_mind"):
        raise ValueError("bad reason")
    # tax block (copy 3)
    subtotal = order.total
    tax_base = subtotal
    if address.country == "SA":
        tax = round(tax_base * 0.15, 2)
    else:
        tax = 0.0
    grand_total = round(subtotal + tax + cart.shipping, 2)
    receipt = {"subtotal": subtotal, "tax": tax, "shipping": cart.shipping, "total": grand_total}
    return -receipt["total"]
