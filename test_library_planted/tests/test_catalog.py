from core.catalog import search


def test_search_by_title():
    assert search([], title="x") == []
