"""Runs a full scan: acquire code -> analyze -> score -> save. Called in a background thread."""
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from ..models import Assignment, FileResult, Issue, Scan, get_session
from . import complexity, deps, duplication, java, repo, scoring, tests_check

MANIFESTS = ("requirements.txt", "pom.xml", "build.gradle", "build.gradle.kts")


def _new_file_stats() -> dict:
    """An empty per-file record, used as the default for a newly seen path."""
    return {"lines": 0, "max_cc": 0, "cc_n": 0, "dup": 0, "tested": None, "hours": 0.0}


def run_scan(scan_id: int, source: str) -> None:
    """Run a complete scan and record the outcome against `scan_id`.

    Any failure is caught and stored as the scan's error, so a bad repository
    produces a failed scan the user can read rather than a server error.
    """
    _set_status(scan_id, "running")
    ws = None
    try:
        ws = repo.acquire(source)
        _analyze_into_db(scan_id, ws)
    except Exception as e:  # keep the app alive; surface the error in the UI
        _set_status(scan_id, "failed", error=f"{type(e).__name__}: {e}"[:500])
    finally:
        if ws:
            ws.remove()


def _set_status(scan_id: int, status: str, error: str | None = None) -> None:
    """Move a scan to a new status, optionally recording why it failed."""
    with get_session() as db:
        scan = db.get(Scan, scan_id)
        scan.status = status
        if error:
            scan.error = error
            scan.finished_at = datetime.now(timezone.utc)
        db.add(scan); db.commit()


def _read_sources(root: Path) -> dict[str, str]:
    """Read every source file under `root` into a path-to-text mapping."""
    files = {p.relative_to(root).as_posix(): p.read_text(errors="ignore") for p in repo.source_files(root)}
    if not files:
        raise ValueError("No Python or Java source files found in this repository.")
    return files


def _measure_complexity(files: dict[str, str], per_file: dict) -> list[scoring.Finding]:
    """Run the complexity analysers and accumulate per-file statistics."""
    findings = []
    for path, src in files.items():
        if repo.language_of(path) == "java":
            per_file[path]["lines"] = java.count_code_lines(src)
            funcs = java.analyze(src)
        else:
            per_file[path]["lines"] = repo.count_code_lines(src)
            funcs = complexity.analyze(src)
        if funcs:
            per_file[path]["max_cc"] = funcs[0].complexity
            per_file[path]["cc_n"] = len(funcs)
            findings += scoring.complexity_findings(path, funcs)
    return findings


def _measure_duplication(files: dict[str, str], per_file: dict) -> list[scoring.Finding]:
    """Run the duplicate detector across all files at once."""
    blocks = duplication.analyze(files)
    for b in blocks:
        per_file[b.path]["dup"] += 1
        for other in b.also_in:
            per_file[other.rsplit(":", 1)[0]]["dup"] += 1
    return scoring.duplication_findings(blocks)


def _measure_tests(files: dict[str, str], per_file: dict) -> list[scoring.Finding]:
    """Decide, for each source file, whether a test covers it."""
    findings = []
    for path, ok in tests_check.analyze(files).items():
        per_file[path]["tested"] = ok
        if not ok:
            findings += scoring.testing_findings(path, per_file[path]["lines"])
    return findings


def _measure_dependencies(root: Path, notes: list[str]) -> list[scoring.Finding]:
    """Audit the manifests, noting when a check could not be performed."""
    if any((root / m).exists() for m in MANIFESTS):
        return scoring.dependency_findings(deps.analyze(root))
    notes.append("No dependency manifest found (requirements.txt, pom.xml or build.gradle), "
                 "so dependency debt is not included in the total.")
    return []


def _analyze_into_db(scan_id: int, ws: repo.Workspace) -> None:
    """Run all five analysers over a workspace and persist the result."""
    files = _read_sources(ws.root)
    per_file: dict[str, dict] = defaultdict(_new_file_stats)
    notes: list[str] = []

    findings = _measure_complexity(files, per_file)
    findings += _measure_duplication(files, per_file)
    findings += _measure_tests(files, per_file)
    findings += _measure_dependencies(ws.root, notes)

    if not any(f.category == "complexity" for f in findings):
        notes.append("No function exceeded the complexity limit of 10 — that part of the code is healthy.")

    by_cat: dict[str, float] = defaultdict(float)
    for f in findings:
        by_cat[f.category] += f.debt_hours
        if f.path in per_file:
            per_file[f.path]["hours"] += f.debt_hours

    _persist(scan_id, files, per_file, findings, by_cat, notes)


def _persist(scan_id, files, per_file, findings, by_cat, notes) -> None:
    """Write the file results, findings and scan totals to the database."""
    total = round(sum(by_cat.values()), 1)
    loc = sum(v["lines"] for v in per_file.values())
    with get_session() as db:
        scan = db.get(Scan, scan_id)
        scan.files_scanned = len(files)
        scan.lines_of_code = loc
        scan.language = repo.dominant_language(list(files))
        scan.total_hours = total
        scan.complexity_hours = round(by_cat["complexity"], 1)
        scan.duplication_hours = round(by_cat["duplication"], 1)
        scan.dependency_hours = round(by_cat["dependency"], 1)
        scan.testing_hours = round(by_cat["testing"], 1)
        scan.grade = scoring.grade(total, loc)
        scan.notes = " ".join(notes) or None
        scan.status = "done"
        scan.finished_at = datetime.now(timezone.utc)
        db.add(scan)
        for path, v in per_file.items():
            db.add(FileResult(scan_id=scan_id, path=path, lines=v["lines"], max_complexity=v["max_cc"],
                              complex_functions=v["cc_n"], duplicate_blocks=v["dup"],
                              has_tests=v["tested"], hours=round(v["hours"], 1)))
        for f in sorted(findings, key=lambda f: -f.leverage):
            db.add(Issue(scan_id=scan_id, category=f.category, key=f.key, path=f.path, line=f.line,
                         title=f.title, detail=f.detail, fix_hours=f.fix_hours, debt_hours=round(f.debt_hours, 1)))
        _verify_assignments(db, scan.repo_id, {f.key for f in findings})
        db.commit()


def _verify_assignments(db, repo_id: int, live_keys: set[str]) -> None:
    """An assignment whose finding no longer shows up in the latest scan is done — verified by the tool, not by the developer."""
    from sqlmodel import select
    for a in db.exec(select(Assignment).where(Assignment.repo_id == repo_id, Assignment.status != "fixed")).all():
        if a.issue_key not in live_keys:
            a.status = "fixed"
            a.fixed_at = datetime.now(timezone.utc)
            db.add(a)
