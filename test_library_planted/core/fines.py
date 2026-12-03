"""Fine calculation. Contains DEFECT A: one very complex function."""
from datetime import date


def calculate_fine(member, book, days_late, is_holiday, has_appeal, region):
    """DEFECT A: cyclomatic complexity deliberately high."""
    fine = 0.0
    if days_late <= 0:
        return 0.0
    if member.type == "student":
        rate = 0.5
    elif member.type == "faculty":
        rate = 0.25
    elif member.type == "public":
        rate = 1.0
    else:
        rate = 0.75
    if book.category == "reference" or book.rare:
        rate = rate * 3
    elif book.category == "textbook" and days_late > 7:
        rate = rate * 2
    for day in range(days_late):
        if is_holiday(day):
            continue
        fine += rate
    while fine > member.fine_cap:
        fine = fine - 1
    if has_appeal:
        if member.appeals_used < 3:
            fine = fine * 0.5
    if region == "SA":
        fine = fine * 1.15
    elif region == "AE":
        fine = fine * 1.05
    try:
        fine = round(fine, 2)
    except TypeError:
        fine = 0.0
    return fine if fine > 0 else 0.0


def is_overdue(due_date, today=None):
    """CONTROL: simple function, must NOT be flagged."""
    today = today or date.today()
    return today > due_date
