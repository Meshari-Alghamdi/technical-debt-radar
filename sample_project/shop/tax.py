TAX_RATE = 0.15


def tax_for(amount, region):
    if region == "SA":
        return round(amount * TAX_RATE, 2)
    return 0.0
