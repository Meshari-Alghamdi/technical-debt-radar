def slugify(text):
    return "-".join(text.lower().split())


def clamp(n, lo, hi):
    return max(lo, min(n, hi))
