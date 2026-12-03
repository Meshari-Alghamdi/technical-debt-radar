"""Return handling. Contains DEFECT D (duplicated block, copy 2)."""


def process_return(loan, book, today):
    book.copies_available += 1
    loan.returned_at = today
    return loan


def build_receipt(member, book, loan, branch):
    """DEFECT D copy 2 of 3."""
    header = f"{branch.name} - {branch.city}"
    member_line = f"{member.name} (#{member.id})"
    book_line = f"{book.title} by {book.author}"
    issued = loan.issued_at.strftime("%Y-%m-%d")
    due = loan.due_at.strftime("%Y-%m-%d")
    barcode = "".join(str(ord(c) % 10) for c in book.isbn)
    footer = "Please return on time to avoid fines."
    body = [header, member_line, book_line, issued, due, barcode, footer]
    return "\n".join(str(part) for part in body)
