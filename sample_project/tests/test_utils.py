from shop.utils import slugify, clamp


def test_slugify():
    assert slugify("Hello World") == "hello-world"


def test_clamp():
    assert clamp(5, 0, 3) == 3
