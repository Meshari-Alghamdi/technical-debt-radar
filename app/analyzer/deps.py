"""Check declared dependencies for outdated versions and known vulnerabilities.

Supported manifests:
- requirements.txt  (Python, pinned with ==)   -> PyPI + OSV ecosystem "PyPI"
- pom.xml           (Java / Maven)             -> Maven Central + OSV ecosystem "Maven"
- build.gradle(.kts)(Java / Gradle)            -> Maven Central + OSV ecosystem "Maven"

Both APIs are public and keyless. Without internet the check degrades gracefully:
packages are simply reported as unchecked instead of failing the scan.
"""
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

TIMEOUT = 10
_REQ_LINE = re.compile(r"^\s*([A-Za-z0-9_.\-]+)\s*==\s*([0-9][A-Za-z0-9.\-]*)")
# group:artifact:version  — Gradle short form
_GRADLE_LINE = re.compile(
    r"""(?:implementation|api|compile|testImplementation|runtimeOnly)\s*\(?\s*['"]"""
    r"""([\w.\-]+):([\w.\-]+):([\w.\-]+)['"]""")


@dataclass
class Dependency:
    """One declared dependency, with what the audit found out about it."""
    name: str
    version: str
    ecosystem: str = "PyPI"   # "PyPI" or "Maven"
    latest: str | None = None
    majors_behind: int = 0
    vulns: list[str] = field(default_factory=list)
    checked: bool = False

    @property
    def outdated(self) -> bool:
        """True when a newer major version exists — the case worth reporting."""
        return self.majors_behind >= 1


def _get_json(url: str, data: dict | None = None) -> dict | None:
    """Fetch JSON from `url`, returning None on any failure.

    Every network error is treated the same way: no answer. The caller marks the
    package unchecked rather than failing the scan (FR-6.7, SI-5).
    """
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "debt-radar/1.0"})
        if data is not None:
            req.data = json.dumps(data).encode()
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.load(r)
    except Exception:
        return None


def _major(v: str) -> int:
    """Return the major component of a version string, or None if it has no number."""
    m = re.match(r"(\d+)", v)
    return int(m.group(1)) if m else 0


def parse_requirements(root: Path) -> list[Dependency]:
    """Parse a Python requirements.txt into pinned name/version pairs."""
    req = root / "requirements.txt"
    if not req.exists():
        return []
    deps = []
    for line in req.read_text(errors="ignore").splitlines():
        m = _REQ_LINE.match(line)
        if m:
            deps.append(Dependency(name=m.group(1).lower(), version=m.group(2)))
    return deps


def _local(tag: str) -> str:
    """'{namespace}groupId' -> 'groupId'."""
    return tag.split("}")[-1]


def _child_text(el, name: str) -> str | None:
    """Return the text of a direct child element, ignoring the XML namespace."""
    for child in el:
        if _local(child.tag) == name and child.text:
            return child.text.strip()
    return None


def _pom_properties(tree) -> dict[str, str]:
    """Collect a pom.xml's <properties> so ${placeholders} can be resolved."""
    for el in tree.iter():
        if _local(el.tag) == "properties":
            return {_local(c.tag): (c.text or "").strip() for c in el}
    return {}


def _resolve(version: str, props: dict[str, str]) -> str:
    """Expand a ${property} reference against the pom's property table."""
    m = re.fullmatch(r"\$\{([\w.\-]+)\}", version)
    return props.get(m.group(1), "") if m else version


def parse_maven(root: Path) -> list[Dependency]:
    """Read <dependency> entries from pom.xml, resolving simple ${property} versions."""
    pom = root / "pom.xml"
    if not pom.exists():
        return []
    try:
        tree = ET.fromstring(pom.read_text(errors="ignore"))
    except ET.ParseError:
        return []
    props = _pom_properties(tree)
    deps = []
    for d in (el for el in tree.iter() if _local(el.tag) == "dependency"):
        gid, aid, ver = _child_text(d, "groupId"), _child_text(d, "artifactId"), _child_text(d, "version")
        if gid and aid and ver:
            ver = _resolve(ver, props)
            if re.match(r"^\d", ver):
                deps.append(Dependency(name=f"{gid}:{aid}", version=ver, ecosystem="Maven"))
    return deps


def parse_gradle(root: Path) -> list[Dependency]:
    """Parse a build.gradle dependency block, including the short string form."""
    deps = []
    for fname in ("build.gradle", "build.gradle.kts"):
        f = root / fname
        if not f.exists():
            continue
        for m in _GRADLE_LINE.finditer(f.read_text(errors="ignore")):
            gid, aid, ver = m.groups()
            if re.match(r"^\d", ver):
                deps.append(Dependency(name=f"{gid}:{aid}", version=ver, ecosystem="Maven"))
    return deps


def _latest_maven(coord: str) -> str | None:
    """Look up the newest released version of a Maven coordinate."""
    gid, aid = coord.split(":", 1)
    q = f'g:"{gid}" AND a:"{aid}"'
    url = f"https://search.maven.org/solrsearch/select?q={urllib.parse.quote(q)}&rows=1&wt=json"
    data = _get_json(url)
    try:
        return data["response"]["docs"][0]["latestVersion"]
    except Exception:
        return None


def analyze(root: Path) -> list[Dependency]:
    """Audit every manifest found under `root`.

    Returns one Dependency per declared package. A package the services could not be
    asked about is returned with checked=False, which the report shows as unchecked.
    """
    deps = parse_requirements(root) + parse_maven(root) + parse_gradle(root)
    for d in deps:
        if d.ecosystem == "PyPI":
            info = _get_json(f"https://pypi.org/pypi/{d.name}/json")
            if info:
                d.latest = info["info"]["version"]
        else:
            d.latest = _latest_maven(d.name)
        if d.latest:
            d.majors_behind = max(0, _major(d.latest) - _major(d.version))
            d.checked = True

        osv = _get_json("https://api.osv.dev/v1/query",
                        {"package": {"name": d.name, "ecosystem": d.ecosystem},
                         "version": d.version})
        if osv and osv.get("vulns"):
            d.vulns = [v.get("id", "?") for v in osv["vulns"]][:5]
            d.checked = True
    return deps
