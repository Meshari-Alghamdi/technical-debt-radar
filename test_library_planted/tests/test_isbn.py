from core.isbn import normalize, is_valid


def test_normalize():
    assert normalize("978-0-13-235088-4") == "9780132350884"


def test_is_valid():
    assert is_valid("978-0-13-235088-4")
