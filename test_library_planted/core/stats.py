"""Statistics. Contains DEFECT E (duplicated block, copy 2)."""


def summarize_month(loans, members):
    """DEFECT E copy 2 of 2."""
    total = len(loans)
    returned = len([l for l in loans if l.returned_at])
    late = len([l for l in loans if l.returned_at and l.returned_at > l.due_at])
    unique_members = len({l.member_id for l in loans})
    rate = (returned / total * 100) if total else 0.0
    late_rate = (late / returned * 100) if returned else 0.0
    active = len([m for m in members if m.active_loans > 0])
    return {"total": total, "returned": returned, "late": late,
            "unique": unique_members, "rate": rate, "late_rate": late_rate, "active": active}
