"""Get the code onto disk (git clone or local folder) and list the source files."""
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "env", "node_modules", "__pycache__",
             "build", "dist", ".mypy_cache", ".pytest_cache", "site-packages", "migrations",
             "target", "out", "bin", ".gradle", ".idea"}

LANGUAGES = {".py": "python", ".java": "java"}


@dataclass
class Workspace:
    """A directory to analyse, plus whether this tool is responsible for deleting it."""
    root: Path
    name: str
    cleanup: bool  # True when we cloned into a temp dir

    def remove(self) -> None:
        """Delete the workspace, but only if this tool created it.

        A folder the user pointed at is never removed — only a temporary clone is.
        """
        if self.cleanup:
            shutil.rmtree(self.root, ignore_errors=True)


def acquire(source: str) -> Workspace:
    """Return a Workspace for a git URL or a local path."""
    source = source.strip()
    if re.match(r"^(https?://|git@)", source):
        tmp = Path(tempfile.mkdtemp(prefix="debtradar_"))
        subprocess.run(
            ["git", "clone", "--depth", "1", "--quiet", source, str(tmp)],
            check=True, capture_output=True, text=True, timeout=180,
        )
        name = source.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
        return Workspace(root=tmp, name=name, cleanup=True)

    path = Path(source).expanduser().resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"Folder not found: {path}")
    return Workspace(root=path, name=path.name, cleanup=False)


def source_files(root: Path) -> list[Path]:
    """All analyzable source files (currently Python and Java)."""
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            if Path(f).suffix in LANGUAGES:
                files.append(Path(dirpath) / f)
    return sorted(files)


def language_of(path: str) -> str:
    """Return the language a file belongs to, by extension, or None."""
    return LANGUAGES.get(Path(path).suffix, "unknown")


def dominant_language(paths: list[str]) -> str:
    """The language most of the repo is written in — shown in the report."""
    counts: dict[str, int] = {}
    for p in paths:
        lang = language_of(p)
        counts[lang] = counts.get(lang, 0) + 1
    return max(counts, key=counts.get) if counts else "unknown"


def count_code_lines(text: str) -> int:
    """Non-blank, non-comment lines."""
    return sum(1 for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#"))
