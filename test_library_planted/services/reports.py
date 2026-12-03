"""Reporting. Contains DEFECT D (duplicated block, copy 3) and DEFECT E (second duplicate, copy 1)."""


def build_receipt(member, book, loan, branch):
    """DEFECT D copy 3 of 3."""
    header = f"{branch.name} - {branch.city}"
    member_line = f"{member.name} (#{member.id})"
    book_line = f"{book.title} by {book.author}"
    issued = loan.issued_at.strftime("%Y-%m-%d")
    due = loan.due_at.strftime("%Y-%m-%d")
    barcode = "".join(str(ord(c) % 10) for c in book.isbn)
    footer = "Please return on time to avoid fines."
    body = [header, member_line, book_line, issued, due, barcode, footer]
    return "\n".join(str(part) for part in body)


def summarize_month(loans, members):
    """DEFECT E copy 1 of 2: duplicated with core/stats.py."""
    total = len(loans)
    returned = len([l for l in loans if l.returned_at])
    late = len([l for l in loans if l.returned_at and l.returned_at > l.due_at])
    unique_members = len({l.member_id for l in loans})
    rate = (returned / total * 100) if total else 0.0
    late_rate = (late / returned * 100) if returned else 0.0
    active = len([m for m in members if m.active_loans > 0])
    return {"total": total, "returned": returned, "late": late,
            "unique": unique_members, "rate": rate, "late_rate": late_rate, "active": active}
