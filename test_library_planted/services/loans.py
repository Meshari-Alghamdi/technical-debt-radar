"""Loan rules. Contains DEFECT B (complex function) and DEFECT D (duplicated block, copy 1)."""


def validate_loan(member, book, branch, today):
    """DEFECT B: complexity deliberately above the limit, but lower than DEFECT A."""
    if member is None or book is None:
        raise ValueError("missing data")
    if member.suspended:
        return False, "member suspended"
    if member.active_loans >= member.loan_limit:
        return False, "loan limit reached"
    if book.copies_available < 1:
        return False, "no copies"
    if book.category == "reference":
        return False, "reference books cannot be borrowed"
    if branch.closed_days and today.weekday() in branch.closed_days:
        return False, "branch closed"
    if member.unpaid_fines > 50:
        return False, "unpaid fines"
    for hold in book.holds:
        if hold.member_id != member.id and hold.priority > 0:
            return False, "reserved by another member"
    return True, "ok"


def build_receipt(member, book, loan, branch):
    """DEFECT D copy 1 of 3: this block is duplicated in returns.py and reports.py."""
    header = f"{branch.name} - {branch.city}"
    member_line = f"{member.name} (#{member.id})"
    book_line = f"{book.title} by {book.author}"
    issued = loan.issued_at.strftime("%Y-%m-%d")
    due = loan.due_at.strftime("%Y-%m-%d")
    barcode = "".join(str(ord(c) % 10) for c in book.isbn)
    footer = "Please return on time to avoid fines."
    body = [header, member_line, book_line, issued, due, barcode, footer]
    return "\n".join(str(part) for part in body)
