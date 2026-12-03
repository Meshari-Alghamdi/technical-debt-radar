# Technical Debt Radar

Measures the technical debt of a **Python or Java** repository, converts it to **hours of cleanup work**,
and tells you which fixes give the best return.

## Security note

`TDR_SECRET` signs session cookies. Leave it unset and a random key is generated per run,
which is fine locally but signs everyone out on restart. Set it for any real deployment, and
put the app behind HTTPS. The database file (`debt_radar.db`) is created on first run and is
git-ignored — it holds accounts and password hashes and should never be committed.

## Documentation

| Document | For |
|---|---|
| [docs/INSTALL.md](docs/INSTALL.md) | Installing on a clean machine, with a troubleshooting table |
| [docs/USER_MANUAL.md](docs/USER_MANUAL.md) | Using the tool, reading a report, and what it does *not* tell you |

## Run it (3 steps)

```bash
pip install -r requirements.txt
python run.py
# open http://localhost:8000
```

Create an account (pick a role), then paste a public GitHub URL or a local folder path and click **Analyze**.

## Roles and the fix workflow

| Role | Sees | Can do |
|---|---|---|
| Developer | Own repositories, full file-level report | Run scans, work on assigned findings, mark a task *in progress* |
| Team lead | All repositories, full report | Everything above, plus assign any finding to a developer |
| Manager | Grade, cost, category split, trend, fix progress | Read-only overview, no file detail |

An assignment's status is **verified by the tool, not by the developer**: each finding has a stable key
(function name, file group, or package — never a line number). When the repository is scanned again and
that key no longer appears, the assignment is marked *fixed* automatically. If it still appears, it stays
open regardless of what the developer says. The report header shows "N of M assigned fixes verified".

To test right now, paste the full path of the `sample_project` folder — it contains
deliberate debt (a 20-complexity function, a tax block copy-pasted into 3 files, outdated
`flask`/`requests`, and two untested modules).

## What it checks

| Check | Tool / method | Debt formula |
|---|---|---|
| Complex functions | Python: `radon`. Java: own parser (brace matching + decision-point counting), threshold 10 | 1 h per 5 points over the limit |
| Copy-pasted code | 6-line normalized window hashing across files | 0.5 h per copy |
| Untested code | Python: no `test_<name>.py` and not imported by a test. Java: no `<Name>Test.java` and not referenced by a test | 1 h per 100 untested lines |
| Dependencies | `requirements.txt` → PyPI, `pom.xml` / `build.gradle` → Maven Central, both → OSV.dev for vulnerabilities | 2 h per vulnerability, 1 h per major version behind |

Grade = debt hours per 1000 lines: A < 5, B < 12, C < 25, D < 45, else F.
All constants live in `app/analyzer/scoring.py`.

Recommendations are ranked by **debt removed ÷ hours to fix**.

## Tests

```bash
pip install -r requirements-dev.txt
pytest                      # 58 tests, ~5 s
pytest --cov=app            # coverage report (93 %)
```

Tests cover the formula, both complexity analyzers, duplicate detection, the test-presence
heuristic, all three manifest parsers, source discovery, login and role permissions, the assignment
workflow including tool-verified completion, and the full pipeline end-to-end through the web app. Network calls are stubbed so the suite runs offline.

## The tool scanned itself

We pointed the radar at its own repository during development:

| | Before refactor | After refactor |
|---|---|---|
| Debt | 9.8 h | 4.0 h |
| Grade | B | **A** |
| Functions over the complexity limit | 4 in `app/` | 0 |

The three findings that remain are all inside `sample_project/`, which is dirty on purpose.

## Project layout

```
app/
  main.py              routes: auth, home, scan, report, assignments, tasks
  auth.py              password hashing, sessions, role checks
  models.py            SQLite tables: User, Repo, Scan, FileResult, Issue, Assignment
  analyzer/
    repo.py            git clone or local folder, list .py files
    complexity.py      Python complexity (radon wrapper)
    java.py            Java complexity parser and line counter
    duplication.py     copy-paste detector
    tests_check.py     test-presence heuristic
    deps.py            requirements.txt vs PyPI / OSV
    scoring.py         the formula + recommendation text
    runner.py          orchestrates a scan in a background thread
  templates/           Jinja2 pages
  static/style.css
sample_project/        demo repo full of debt (on purpose)
test_library_planted/  second demo with counted, documented defects for verification
tests/                 pytest suite
run.py
```

## Scope (v1)

In: public git repos or local folders, Python and Java, dependency manifests `requirements.txt` / `pom.xml` / `build.gradle`, three user roles with tool-verified assignment tracking.
Out (future work): GitHub OAuth for private repos, JavaScript/C#, real coverage reports, CI integration.

## Notes

- Dependency checks need internet. Without it, packages are simply reported as unchecked.
- Chart.js is bundled in `app/static/`, so the report works with no internet connection.
- Set `TDR_SECRET` in the environment for a real deployment; the default session key is for local use only.
- The database file `debt_radar.db` is created next to `run.py`; delete it to start fresh.
