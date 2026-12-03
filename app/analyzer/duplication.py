"""Detect copy-pasted blocks across files.

Approach: normalize each line (strip whitespace, drop comments), slide a window
of WINDOW lines over every file, hash each window. A hash that appears in two
different places is a duplicate. Overlapping windows are merged into one block.
"""
import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

WINDOW = 6          # minimum block size in lines to count as a duplicate
_STRIP = re.compile(r"(#|//).*$")


@dataclass
class DuplicateBlock:
    """A run of lines that appears identically in more than one place."""
    path: str
    start_line: int
    end_line: int
    also_in: list[str]   # other locations sharing this block, "path:line"

    @property
    def lines(self) -> int:
        """How many lines this block spans."""
        return self.end_line - self.start_line + 1


SKIP_PREFIXES = ("import ", "from ", "package ", "@", "//", "*", "/*", '"""', "'''")
SKIP_EXACT = {"{", "}", "};", "});", ")", "(", "return;", "else", "else {", "try {", "break;"}


def _normalize(text: str) -> list[tuple[int, str]]:
    """Drop imports, comments and lone braces so they don't fake a duplicate."""
    out = []
    for i, raw in enumerate(text.splitlines(), start=1):
        ln = _STRIP.sub("", raw).strip()
        if ln and len(ln) > 3 and ln not in SKIP_EXACT and not ln.startswith(SKIP_PREFIXES):
            out.append((i, re.sub(r"\s+", " ", ln)))
    return out


Span = tuple[int, int, frozenset]          # (start_line, end_line, other locations)


def _index_windows(files: dict[str, str]) -> dict[str, list[tuple[str, int, int]]]:
    """hash -> every (path, start, end) where that WINDOW-line chunk occurs."""
    index: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
    for path, text in files.items():
        norm = _normalize(text)
        for i in range(len(norm) - WINDOW + 1):
            chunk = "\n".join(ln for _, ln in norm[i:i + WINDOW])
            h = hashlib.md5(chunk.encode()).hexdigest()
            index[h].append((path, norm[i][0], norm[i + WINDOW - 1][0]))
    return index


def _spans_per_file(index) -> dict[str, list[Span]]:
    """Keep only chunks seen in 2+ places, grouped by the file they appear in."""
    hits: dict[str, list[Span]] = defaultdict(list)
    for locs in index.values():
        if len(locs) < 2:
            continue
        for path, s, e in locs:
            others = frozenset(f"{p}:{ls}" for p, ls, _ in locs if (p, ls) != (path, s))
            hits[path].append((s, e, others))
    return hits


def _one_per_file(locs: frozenset) -> list[str]:
    """Keep the earliest line per other file, e.g. 'a.py:51' not 'a.py:51, a.py:52'."""
    best: dict[str, int] = {}
    for loc in locs:
        f, ln = loc.rsplit(":", 1)
        best[f] = min(best.get(f, 10**9), int(ln))
    return [f"{f}:{ln}" for f, ln in sorted(best.items())]


def _merge_spans(path: str, spans: list[Span]) -> list[DuplicateBlock]:
    """Overlapping or adjacent windows in one file become a single block."""
    spans.sort()
    blocks: list[DuplicateBlock] = []
    cur_s, cur_e, cur_o = spans[0]
    for s, e, o in spans[1:]:
        if s <= cur_e + 1:
            cur_e, cur_o = max(cur_e, e), cur_o | o
        else:
            blocks.append(DuplicateBlock(path, cur_s, cur_e, _one_per_file(cur_o)))
            cur_s, cur_e, cur_o = s, e, o
    blocks.append(DuplicateBlock(path, cur_s, cur_e, _one_per_file(cur_o)))
    return blocks


def _dedupe_groups(blocks: list[DuplicateBlock]) -> list[DuplicateBlock]:
    """The same copy-pasted block shows up once per file; report each group once
    (from its largest copy) so one fix = one recommendation."""
    seen: set[frozenset] = set()
    unique: list[DuplicateBlock] = []
    for b in sorted(blocks, key=lambda b: -b.lines):
        group = frozenset([b.path] + [x.rsplit(":", 1)[0] for x in b.also_in])
        if group not in seen:
            seen.add(group)
            unique.append(b)
    return unique


def analyze(files: dict[str, str]) -> list[DuplicateBlock]:
    """files: {relative_path: source}. Returns one block per duplicated group."""
    hits = _spans_per_file(_index_windows(files))
    blocks = [b for path, spans in hits.items() for b in _merge_spans(path, spans)]
    return _dedupe_groups(blocks)
