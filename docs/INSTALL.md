# Installation

This guide installs Technical Debt Radar on a machine that has nothing on it yet. It takes
about five minutes. Nothing is installed system-wide: everything lives in one folder and a
virtual environment you can delete afterwards.

---

## 1. Prerequisites

| Requirement | Why | How to check |
|---|---|---|
| **Python 3.11 or later** | The application is written against 3.11 | `python --version` |
| **Git** | Only needed to scan a repository by URL. Scanning a local folder works without it | `git --version` |
| A browser | Chrome, Edge or Firefox, current version | — |

If `python --version` reports 3.10 or lower, or the command is not found, install Python from
<https://www.python.org/downloads/>. On Windows, tick **"Add python.exe to PATH"** during the
install — skipping it is the single most common cause of "python is not recognised" afterwards.

> On some systems the command is `python3` rather than `python`. If `python` does not work,
> try `python3` everywhere in this guide.

---

## 2. Get the code

Either unzip the submitted archive, or clone the repository:

```bash
git clone https://github.com/<group-1-repo>/debt-radar.git
cd debt-radar
```

---

## 3. Create a virtual environment

A virtual environment keeps this project's packages separate from everything else on the
machine, so nothing you install here can break another project.

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

The prompt now begins with `(.venv)`. If it does not, the environment is not active and the
next step will install into the wrong place.

> **PowerShell refuses to run the activate script?** Windows blocks scripts by default. Run
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and try again. The change
> applies only to that one window.

---

## 4. Install the dependencies

```bash
pip install -r requirements.txt
```

This installs FastAPI, Uvicorn, SQLModel, Jinja2 and radon — six packages and what they
depend on. It needs an internet connection and takes under a minute.

To run the test suite as well, also install the development requirements:

```bash
pip install -r requirements-dev.txt
```

---

## 5. Start it

```bash
python run.py
```

You should see:

```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Application startup complete.
```

Open <http://localhost:8000> in your browser. The database file `debt_radar.db` is created
automatically next to `run.py` the first time the application starts; you do not create it
yourself.

Press **Ctrl + C** in the terminal to stop the server.

---

## 6. Check that it works

Create an account, then paste the full path of the `sample_project` folder that came with
the code and press **Analyze**. The scan should finish in a second or two and report a grade
with several findings. That folder contains deliberate problems, so an unhealthy grade is the
correct result — it means the analysers are working.

To verify the installation more rigorously, run the test suite:

```bash
pytest -q
```

All 58 tests should pass. They run entirely offline.

---

## Troubleshooting

| What you see | What it means | What to do |
|---|---|---|
| `python is not recognised` | Python is not on PATH | Reinstall Python with "Add to PATH" ticked, or use the full path to `python.exe` |
| `No module named fastapi` | The virtual environment is not active, or step 4 was skipped | Re-activate the environment (step 3), then run step 4 again |
| `[Errno 48] Address already in use` | Port 8000 is taken by something else | Stop the other program, or edit the port in `run.py` |
| `ModuleNotFoundError: itsdangerous` | An incomplete install | `pip install -r requirements.txt` again |
| Charts do not appear | Usually a cached old page | Hard-refresh with Ctrl + F5. The chart library is bundled locally, so this is not a network problem |
| Every dependency says *unchecked* | No internet access | Expected. The rest of the report is unaffected — see the user manual |
| `git: command not found` when scanning a URL | Git is not installed | Install Git, or scan a local folder instead |
| A scan fails immediately | The path or URL is wrong | Use the **full** path, not a relative one. Check the repository is public |

---

## Uninstalling

Delete the project folder. Nothing was installed outside it. If you want to keep the code but
clear the data, delete `debt_radar.db` — a fresh, empty database is created on the next start.

---

## For a real deployment

The defaults are meant for local use. Two things should change if this is ever hosted:

- Set `TDR_SECRET` in the environment to a long random string. The built-in session key is a
  development default and is not secret.
- Put the application behind HTTPS. Session cookies should not travel over plain HTTP.
