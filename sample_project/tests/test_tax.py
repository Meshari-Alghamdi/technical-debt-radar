from shop.tax import tax_for


def test_tax_sa():
    assert tax_for(100, "SA") == 15.0
