"""Cyclomatic complexity for Java, without needing a full Java parser.

How it works:
1. Strip comments and string/char literals so keywords inside them are not counted.
2. Find method signatures with a regex, then walk braces to find each method's body.
3. Complexity = 1 + number of decision points in the body
   (if, else if, for, while, case, catch, &&, ||, ?:).

This is the standard definition of cyclomatic complexity, so the numbers are
directly comparable to the ones radon produces for Python.
"""
import re
from dataclasses import dataclass

from .complexity import ComplexFunction, THRESHOLD

_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_LINE_COMMENT = re.compile(r"//[^\n]*")
_STRING = re.compile(r'"(?:\\.|[^"\\])*"')
_CHAR = re.compile(r"'(?:\\.|[^'\\])'")

# modifiers/return type/name(params) followed by { — excludes control keywords
_METHOD = re.compile(
    r"^[ \t]*(?:(?:public|private|protected|static|final|abstract|synchronized|native|default|strictfp)\s+)*"
    r"(?:<[^>]+>\s*)?"                      # generic type params
    r"(?:[\w.$<>\[\],\s?]+\s+)?"            # return type (absent for constructors)
    r"(\w+)\s*\([^;{)]*\)\s*(?:throws\s[\w.,\s]+)?\{",
    re.M,
)
_NOT_METHODS = {"if", "for", "while", "switch", "catch", "try", "do", "else",
                "synchronized", "return", "new", "case"}

_DECISIONS = [
    (re.compile(r"\bif\s*\("), 1),
    (re.compile(r"\bfor\s*\("), 1),
    (re.compile(r"\bwhile\s*\("), 1),
    (re.compile(r"\bcase\b"), 1),
    (re.compile(r"\bcatch\s*\("), 1),
    (re.compile(r"&&"), 1),
    (re.compile(r"\|\|"), 1),
    (re.compile(r"\?[^:]{0,80}:"), 1),   # ternary
]


def _blank_out(text: str) -> str:
    """Replace comments and literals with spaces, keeping line numbers intact."""
    def spaces(m):
        """Replace a matched region with spaces of the same length.

        Blanking rather than deleting is what keeps line numbers correct after comments
        and string literals are removed.
        """
        return re.sub(r"[^\n]", " ", m.group(0))
    text = _BLOCK_COMMENT.sub(spaces, text)
    text = _LINE_COMMENT.sub(spaces, text)
    text = _STRING.sub(spaces, text)
    text = _CHAR.sub(spaces, text)
    return text


def _body_end(text: str, open_brace: int) -> int:
    """Index just past the matching closing brace."""
    depth = 0
    for i in range(open_brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(text)


def analyze(source: str) -> list[ComplexFunction]:
    """Return the Java methods in `source` whose complexity exceeds THRESHOLD.

    Comments and string literals are blanked first, so a keyword inside either cannot
    be counted as a decision point; method bodies are then found by brace matching.
    """
    clean = _blank_out(source)
    found = []
    for m in _METHOD.finditer(clean):
        name = m.group(1)
        if name in _NOT_METHODS:
            continue
        start = clean.index("{", m.start())
        end = _body_end(clean, start)
        body = clean[start:end]
        cc = 1 + sum(len(pat.findall(body)) * w for pat, w in _DECISIONS)
        if cc > THRESHOLD:
            line = clean.count("\n", 0, m.start()) + 1
            found.append(ComplexFunction(name, line, cc))
    return sorted(found, key=lambda f: -f.complexity)


def count_code_lines(text: str) -> int:
    """Count executable Java lines, skipping comments, blanks and lone braces."""
    clean = _blank_out(text)
    return sum(1 for ln in clean.splitlines()
               if ln.strip() and ln.strip() not in ("{", "}", "};"))
