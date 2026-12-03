"""ISBN helpers. CONTROL: small, clean, and covered by tests."""


def normalize(raw):
    return "".join(ch for ch in raw if ch.isdigit() or ch == "X")


def is_valid(isbn):
    isbn = normalize(isbn)
    return len(isbn) in (10, 13)
