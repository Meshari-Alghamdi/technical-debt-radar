"""The debt formula. Every number here is a tunable assumption, kept in one place
so the report can justify it.

  complexity : 1 hour per 5 points above the threshold (10)
  duplication: 0.5 hour per duplicated copy
  dependency : 2 hours per vulnerable package, 1 hour per major version behind
  testing    : 1 hour per 100 untested lines of code
"""
from dataclasses import dataclass

from .complexity import ComplexFunction, THRESHOLD
from .deps import Dependency
from .duplication import DuplicateBlock

HOURS_PER_5_CC_POINTS = 1.0
HOURS_PER_DUP_COPY = 0.5
HOURS_PER_VULN = 2.0
HOURS_PER_MAJOR_BEHIND = 1.0
HOURS_PER_100_UNTESTED_LINES = 1.0


@dataclass
class Finding:
    """One reported problem, priced in debt hours and in hours to fix."""
    category: str
    path: str
    line: int | None
    title: str
    detail: str
    fix_hours: float
    debt_hours: float
    key: str = ""      # stable identity across scans (function name, file group, package) — not line numbers

    def __post_init__(self):
        """Derive the stable key that identifies this finding across scans."""
        if not self.key:
            self.key = f"{self.category}:{self.path}"

    @property
    def leverage(self) -> float:
        """Debt removed per hour of work — the sort key for recommendations."""
        return self.debt_hours / max(self.fix_hours, 0.25)


def complexity_findings(path: str, funcs: list[ComplexFunction]) -> list[Finding]:
    """Convert over-complex functions into priced findings."""
    out = []
    for f in funcs:
        over = f.complexity - THRESHOLD
        debt = round(over / 5 * HOURS_PER_5_CC_POINTS, 2)
        pieces = max(2, round(f.complexity / 8))
        out.append(Finding(
            "complexity", path, f.line,
            f"Split `{f.name}` (complexity {f.complexity})",
            f"This function has {f.complexity} independent execution paths; the safe limit is {THRESHOLD}. "
            f"Break it into about {pieces} smaller functions, each doing one thing.",
            fix_hours=round(0.5 + over * 0.15, 1), debt_hours=debt,
            key=f"complexity:{path}:{f.name}",
        ))
    return out


def duplication_findings(blocks: list[DuplicateBlock]) -> list[Finding]:
    """Convert duplicate blocks into one finding per group."""
    out = []
    for b in blocks:
        copies = len(b.also_in) + 1
        debt = round(copies * HOURS_PER_DUP_COPY, 2)
        out.append(Finding(
            "duplication", b.path, b.start_line,
            f"Extract {b.lines} duplicated lines into one function",
            f"Lines {b.start_line}-{b.end_line} also appear in {', '.join(b.also_in)}. "
            f"A change in one copy must be repeated in every other copy.",
            fix_hours=round(0.5 + b.lines * 0.05, 1), debt_hours=debt,
            key="duplication:" + "|".join(sorted([b.path] + [x.rsplit(":", 1)[0] for x in b.also_in])),
        ))
    return out


def dependency_findings(deps: list[Dependency]) -> list[Finding]:
    """Convert audited dependencies into findings, skipping healthy ones."""
    out = []
    for d in deps:
        if d.vulns:
            out.append(Finding(
                "dependency", "requirements.txt", None,
                f"Upgrade `{d.name}` {d.version} — {len(d.vulns)} known vulnerabilit{'y' if len(d.vulns)==1 else 'ies'}",
                f"Advisories: {', '.join(d.vulns)}. Latest release is {d.latest or 'unknown'}.",
                fix_hours=1.0, debt_hours=len(d.vulns) * HOURS_PER_VULN,
                key=f"dependency:{d.name}",
            ))
        elif d.outdated:
            out.append(Finding(
                "dependency", "requirements.txt", None,
                f"Upgrade `{d.name}` {d.version} → {d.latest}",
                f"{d.majors_behind} major version(s) behind. Old majors stop receiving fixes.",
                fix_hours=0.5 + d.majors_behind * 0.5, debt_hours=d.majors_behind * HOURS_PER_MAJOR_BEHIND,
                key=f"dependency:{d.name}",
            ))
    return out


def testing_findings(path: str, lines: int) -> list[Finding]:
    """Charge testing debt for an untested file, if it is large enough to matter."""
    if lines < 20:
        return []
    debt = round(lines / 100 * HOURS_PER_100_UNTESTED_LINES, 2)
    return [Finding(
        "testing", path, None,
        f"Add tests for `{path}` ({lines} lines, none tested)",
        "No test file references this module. Start with its public functions.",
        fix_hours=round(lines / 60, 1), debt_hours=debt,
    )]


def grade(total_hours: float, lines_of_code: int) -> str:
    """Debt density: hours per 1000 lines of code."""
    density = total_hours / max(lines_of_code, 1) * 1000
    if density < 5:   return "A"
    if density < 12:  return "B"
    if density < 25:  return "C"
    if density < 45:  return "D"
    return "F"
