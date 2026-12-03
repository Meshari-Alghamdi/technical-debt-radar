def build_invoice(order, address, cart):
    lines = [f"{i.name} x{i.qty}" for i in cart.items]
    # tax block (copy 2)
    subtotal = order.total
    tax_base = subtotal
    if address.country == "SA":
        tax = round(tax_base * 0.15, 2)
    else:
        tax = 0.0
    grand_total = round(subtotal + tax + cart.shipping, 2)
    receipt = {"subtotal": subtotal, "tax": tax, "shipping": cart.shipping, "total": grand_total}
    return {"lines": lines, **receipt}
