"""Find functions whose cyclomatic complexity is above the safe threshold."""
from dataclasses import dataclass

from radon.complexity import cc_visit

THRESHOLD = 10  # industry-standard "keep it under 10" guideline


@dataclass
class ComplexFunction:
    """One function whose cyclomatic complexity is above the reporting threshold."""
    name: str
    line: int
    complexity: int


def analyze(source: str) -> list[ComplexFunction]:
    """Return the Python functions in `source` whose complexity exceeds THRESHOLD.

    A file that does not parse yields an empty list rather than raising, so that one
    unparseable file cannot stop a scan of the whole repository.
    """
    try:
        blocks = cc_visit(source)
    except SyntaxError:
        return []
    found = []
    for b in blocks:
        # cc_visit returns functions, classes and methods; classes carry their methods
        items = getattr(b, "methods", None) or [b]
        for item in items:
            if item.complexity > THRESHOLD:
                found.append(ComplexFunction(item.name, item.lineno, item.complexity))
    return sorted(found, key=lambda f: -f.complexity)
