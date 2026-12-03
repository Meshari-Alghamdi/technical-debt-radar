from datetime import date


def process_order(cart, user, coupon, payment, address):
    total = 0
    if user.is_active:
        if cart.items:
            if coupon:
                if coupon.valid and coupon.expiry > date.today():
                    if coupon.type == "percent":
                        total = cart.total * (1 - coupon.value)
                    elif coupon.type == "fixed":
                        total = cart.total - coupon.value
                    elif coupon.type == "free_shipping":
                        total = cart.total
                        cart.shipping = 0
                    else:
                        total = cart.total
                else:
                    total = cart.total
            else:
                total = cart.total
            if address.country == "SA":
                if address.city in ("Dammam", "Khobar", "Jubail"):
                    cart.shipping = 15
                elif address.city == "Riyadh":
                    cart.shipping = 25
                else:
                    cart.shipping = 35
            else:
                cart.shipping = 90
            if payment.method == "card":
                if payment.card.expired():
                    raise ValueError("card expired")
                if not payment.card.charge(total + cart.shipping):
                    raise ValueError("declined")
            elif payment.method == "apple_pay":
                if not payment.apple.confirm(total + cart.shipping):
                    raise ValueError("declined")
            elif payment.method == "cod":
                if total > 1000:
                    raise ValueError("cod limit")
            else:
                raise ValueError("unknown payment")
        else:
            raise ValueError("empty cart")
    else:
        raise ValueError("inactive user")
    # tax block (copy 1)
    subtotal = total
    tax_base = subtotal
    if address.country == "SA":
        tax = round(tax_base * 0.15, 2)
    else:
        tax = 0.0
    grand_total = round(subtotal + tax + cart.shipping, 2)
    receipt = {"subtotal": subtotal, "tax": tax, "shipping": cart.shipping, "total": grand_total}
    return receipt
