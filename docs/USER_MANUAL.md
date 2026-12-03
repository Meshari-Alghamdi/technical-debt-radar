# User Manual

Technical Debt Radar reads a Python or Java repository and answers one question:
**how much clean-up work does this code owe, and what should be fixed first?**

It does not change your code. It reads it, measures four things, prices them in hours, and
ranks the fixes by what each hour of work buys you.

If you have not installed it yet, see [INSTALL.md](INSTALL.md).

---

## 1. Accounts and roles

Everyone needs an account. The role you choose decides what you see, and the check is enforced
on the server — not by hiding a button.

| Role | Sees | Can do |
|---|---|---|
| **Developer** | Own repositories, full file-level detail | Run scans; work on findings assigned to them; mark a task *in progress* |
| **Team lead** | All repositories, full detail | Everything a developer can, plus assign any finding to a developer |
| **Manager** | Grade, cost, category split, trend, progress — **no file detail** | Read-only overview |

The manager role exists because a manager asking "is this getting better?" does not need to
see which function is messy, and showing them would invite the wrong conversation.

> Choose the role when you register. To change it, an administrator edits the `user` table
> directly; there is no self-service role change in version 1.0.

---

## 2. Running a scan

On the home page, put either of these in the box and press **Analyze**:

- a public Git URL — `https://github.com/user/project`
- a folder on this machine — the **full** path, e.g. `C:\work\my-project` or `/home/me/project`

The scan runs in the background and the page updates as it progresses. A small project
finishes in a second or two; a few thousand lines take a few seconds more. Most of the waiting
time, when there is any, is the dependency audit waiting for an answer from the internet.

**What it looks at.** Every `.py` and `.java` file, excluding build and tooling directories —
`.git`, `venv`, `node_modules`, `build`, `dist`, `target`, `out`, `.gradle`, `.idea`. Blank
lines and comments are not counted as code.

**What it never does.** It does not modify the repository, and it does not delete a folder you
pointed it at. Only a repository it cloned itself is cleaned up afterwards.

---

## 3. Reading the report

### The headline

Two numbers sit at the top: **hours of technical debt** and a **health grade**.

The hours are an estimate of clean-up work, not a measurement of elapsed time. They exist so
that four different kinds of problem can be added together and compared — a complex function
and an outdated library are otherwise impossible to weigh against each other.

The grade comes from **debt density**, not the total:

| Grade | Debt hours per 1,000 lines |
|---|---|
| A | under 5 |
| B | under 12 |
| C | under 25 |
| D | under 45 |
| F | 45 or more |

Density rather than total, because a 100,000-line system will always have more total debt than
a 500-line script without being in worse health.

### The four categories

| Category | What it finds | What it costs |
|---|---|---|
| **Complex functions** | Functions with more than 10 independent paths through them (cyclomatic complexity) | 1 hour per 5 points over the limit |
| **Copy-pasted code** | A block of 6 or more lines appearing in more than one place | 0.5 hours per copy |
| **Untested code** | Source files no test names or imports | 1 hour per 100 untested lines |
| **Dependencies** | Known vulnerabilities, and packages behind by whole major versions | 2 hours per vulnerability, 1 hour per major version |

All five constants live in one file, `app/analyzer/scoring.py`, so they can be recalibrated
without touching any analyser.

### The recommendations

This is the part worth acting on. Findings are ranked by **debt removed ÷ hours to fix** — the
best return per hour of effort — rather than by size. A two-hour problem you can fix in fifteen
minutes ranks above a three-hour problem that takes a day.

Each finding names the file and the function, so you can go straight to it.

---

## 4. Assigning and closing work

A team lead can assign any finding to a developer from the dropdown beside it. The assignment
appears on the **Assignments** page for both of them.

Closure works differently from most trackers, and this is the part worth understanding:

> **A developer cannot mark their own work done.** Each finding has a stable identity — a
> function name, a file group, or a package — never a line number. When the repository is
> scanned again and that finding no longer appears, the assignment closes automatically. If it
> still appears, it stays open regardless of what anyone says.

So the workflow is: assign → fix the code → **scan again**. The report header shows
"N of M assigned fixes verified".

Because identity does not depend on line numbers, adding code above a function does not make
its finding look "fixed", and does not make it look new either.

---

## 5. Tracking progress over time

Every scan of the same repository is kept. The report shows a trend chart of debt across
scans, so you can see whether the code is improving or drifting. Scan after a sprint, or
before and after a clean-up, and compare.

---

## 6. When something cannot be checked

The dependency audit asks PyPI, Maven Central and OSV.dev about your packages. If those
services are unreachable — offline, firewall, or simply slow — the affected packages are
marked **unchecked** rather than silently treated as healthy, and the scan completes normally.

An unchecked package contributes no debt. This means **a report produced offline will show a
lower debt figure than the same repository scanned online**, and the report says so. Do not
compare an offline scan against an online one.

Everything else — complexity, duplication, test presence — works with no internet at all. The
chart library is bundled with the application, so the report renders fully offline.

---

## 7. What this tool does not tell you

Being clear about the limits is part of using it honestly.

- **Test coverage is presence, not execution.** The tool checks whether a test file names or
  imports your module. It does not run your tests and does not measure which lines they reach.
  A test file containing nothing still counts as a test.
- **Complexity is not quality.** A complex function may be correct and well understood. The
  metric flags where to *look*, not what is wrong.
- **The hour figures are a judgement.** They are a consistent scale for comparing problems
  against each other, not a schedule estimate. Use them to rank, not to plan a sprint.
- **Duplication is textual.** Two blocks that do the same thing in different words are not
  detected.
- **It reads code, not intent.** A deliberate copy for a good reason looks exactly like
  careless copy-paste.

---

## 8. Quick reference

| I want to… | Do this |
|---|---|
| Scan a public repository | Paste the Git URL, press **Analyze** |
| Scan code on my machine | Paste the **full** folder path, press **Analyze** |
| See what to fix first | Read the recommendations list — it is already ranked |
| Give work to someone | Team lead: pick a name in the dropdown beside the finding |
| Close an assignment | Fix the code and scan again; it closes itself |
| See whether we are improving | Open the repository and read the trend chart |
| Start from nothing | Stop the server, delete `debt_radar.db`, start again |
| Verify the tool itself | `pytest -q` — 58 tests, offline |
