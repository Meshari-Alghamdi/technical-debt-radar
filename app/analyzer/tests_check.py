"""Which source files have tests? (heuristic — the test suite is never executed)

A module counts as tested when a test file is named after it, or when a test file
references it.

  Python: test_foo.py / foo_test.py, or a test file that imports `foo`
  Java:   FooTest.java / TestFoo.java, or a test file that mentions `Foo`
"""
import re
from pathlib import Path

PY_TEST = re.compile(r"(^test_.*\.py$)|(.*_test\.py$)|(^conftest\.py$)")
JAVA_TEST = re.compile(r"(^Test\w+\.java$)|(\w+Tests?\.java$)")


def is_test_file(rel: str) -> bool:
    """True when a path is a test by either language's naming convention."""
    name = Path(rel).name
    parts = {p.lower() for p in Path(rel).parts[:-1]}
    if "test" in parts or "tests" in parts:
        return True
    return bool(PY_TEST.match(name) or JAVA_TEST.match(name))


def _stem_of_test(name: str) -> str:
    """Return the module name a test file appears to be testing."""
    stem = Path(name).stem
    for prefix in ("test_", "Test"):
        if stem.startswith(prefix):
            stem = stem[len(prefix):]
    for suffix in ("_test", "Tests", "Test"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
    return stem.lower()


_IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", re.M)
_CLASS_NAME = re.compile(r"\b([A-Z]\w+)\b")


def _names_referenced(test_sources: list[str]) -> set[str]:
    """Imports (Python) and capitalised identifiers (Java class names) used inside tests."""
    names: set[str] = set()
    for src in test_sources:
        names |= {(m.group(1) or m.group(2)).split(".")[-1].lower() for m in _IMPORT.finditer(src)}
        names |= {m.group(1).lower() for m in _CLASS_NAME.finditer(src)}
    return names


def analyze(files: dict[str, str]) -> dict[str, bool]:
    """files: {relative_path: source}. Returns {source_path: has_tests}."""
    test_files = {p: s for p, s in files.items() if is_test_file(p)}
    source_files = [p for p in files if p not in test_files and Path(p).name != "__init__.py"]
    covered = {_stem_of_test(p) for p in test_files} | _names_referenced(list(test_files.values()))
    return {p: Path(p).stem.lower() in covered for p in source_files}
