"""Catalog search. CONTROL: clean file, just under the complexity limit, and it HAS tests."""


def search(books, title=None, author=None, year=None, available_only=False):
    """CONTROL: complexity deliberately just below the limit of 10."""
    results = []
    for book in books:
        if title and title.lower() not in book.title.lower():
            continue
        if author and author.lower() not in book.author.lower():
            continue
        if year and book.year != year:
            continue
        if available_only and book.copies_available < 1:
            continue
        results.append(book)
    return results
