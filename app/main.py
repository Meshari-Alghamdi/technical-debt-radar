"""Web app. Pages: login/register, home (repos), scan report (role-aware), my tasks, assignment actions."""
import os
import secrets
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlmodel import select

from . import auth
from .analyzer.runner import run_scan
from .models import Assignment, FileResult, Issue, Repo, Scan, User, get_session, init_db

BASE = Path(__file__).parent
HOURLY_RATE_SAR = 150  # default developer rate used for the cost estimate


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create the database schema once, when the application starts."""
    init_db()
    yield


def _session_secret() -> str:
    """The key that signs session cookies.

    Set TDR_SECRET in the environment for any deployment that outlives one run.
    With it unset we generate a random key at startup rather than ship a known
    default: a hard-coded secret in a public repository is a published secret,
    and anyone holding it can forge a session cookie. The cost of generating one
    is that restarting the server signs everyone out, which is the right trade
    for local use.
    """
    secret = os.environ.get("TDR_SECRET")
    if secret:
        return secret
    print("TDR_SECRET is not set — using a random key for this run; "
          "sessions will not survive a restart.")
    return secrets.token_urlsafe(32)


app = FastAPI(title="Technical Debt Radar", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=_session_secret())
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")


def render(request: Request, name: str, **ctx):
    """Render a template with the variables every page needs."""
    ctx["user"] = auth.current_user(request)
    return templates.TemplateResponse(request, name, ctx)


# ---------------- auth ----------------
@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    """Show the sign-in form."""
    return render(request, "login.html", error=None)


@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    """Sign a user in and start a session."""
    user = auth.authenticate(username.strip(), password)
    if not user:
        return render(request, "login.html", error="Wrong username or password.")
    request.session["user_id"] = user.id
    return RedirectResponse("/", status_code=303)


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    """Show the account-creation form."""
    return render(request, "register.html", error=None, roles=auth.ROLES)


@app.post("/register")
def register(request: Request, username: str = Form(...), name: str = Form(...),
             password: str = Form(...), role: str = Form(...)):
    """Create an account and sign the new user in."""
    try:
        user = auth.create_user(username.strip(), name.strip(), password, role)
    except ValueError as e:
        return render(request, "register.html", error=str(e), roles=auth.ROLES)
    request.session["user_id"] = user.id
    return RedirectResponse("/", status_code=303)


@app.get("/logout")
def logout(request: Request):
    """End the session and return to the sign-in page."""
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


# ---------------- repos ----------------
def _visible_repos(db, user: User):
    """Developers see repos they added; leads and managers see everything."""
    q = select(Repo).order_by(Repo.created_at.desc())
    if user.role == "developer":
        q = q.where(Repo.owner_id == user.id)
    return db.exec(q).all()


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    """List the repositories this user is allowed to see."""
    user = auth.require_user(request)
    with get_session() as db:
        repos = _visible_repos(db, user)
        latest = {r.id: db.exec(select(Scan).where(Scan.repo_id == r.id).order_by(Scan.started_at.desc())).first()
                  for r in repos}
        open_tasks = len(db.exec(select(Assignment).where(Assignment.assignee_id == user.id,
                                                          Assignment.status != "fixed")).all())
    return render(request, "index.html", repos=repos, latest=latest, open_tasks=open_tasks)


@app.post("/scan")
def start_scan(request: Request, source: str = Form(...)):
    """Validate the submitted source and begin a scan in the background."""
    user = auth.require_user(request)
    source = source.strip()
    if not source:
        raise HTTPException(400, "Enter a repository URL or a local folder path.")
    with get_session() as db:
        repo = db.exec(select(Repo).where(Repo.source == source)).first()
        if not repo:
            name = source.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git") or source
            repo = Repo(source=source, name=name, owner_id=user.id)
            db.add(repo); db.commit(); db.refresh(repo)
        scan = Scan(repo_id=repo.id)
        db.add(scan); db.commit(); db.refresh(scan)
        scan_id = scan.id
    threading.Thread(target=run_scan, args=(scan_id, source), daemon=True).start()
    return RedirectResponse(f"/scan/{scan_id}", status_code=303)


@app.post("/repo/{repo_id}/rescan")
def rescan(request: Request, repo_id: int):
    """Scan a known repository again, which also verifies open assignments."""
    auth.require_user(request)
    with get_session() as db:
        repo = db.get(Repo, repo_id)
        if not repo:
            raise HTTPException(404)
        source = repo.source
    return start_scan(request, source=source)


# ---------------- report ----------------
def _load_report(db, scan_id: int) -> dict:
    """Gather everything one report page needs in a single pass."""
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(404)
    repo = db.get(Repo, scan.repo_id)
    history = db.exec(select(Scan).where(Scan.repo_id == repo.id, Scan.status == "done")
                      .order_by(Scan.started_at)).all()
    return dict(
        scan=scan, repo=repo, history=history,
        previous=next((s for s in reversed(history) if s.id < scan_id), None),
        files=db.exec(select(FileResult).where(FileResult.scan_id == scan_id).order_by(FileResult.hours.desc())).all(),
        issues=db.exec(select(Issue).where(Issue.scan_id == scan_id)).all(),
        assignments=db.exec(select(Assignment).where(Assignment.repo_id == repo.id)).all(),
        developers=db.exec(select(User).where(User.role == "developer").order_by(User.name)).all(),
        users_by_id={u.id: u for u in db.exec(select(User)).all()},
    )


def _assignment_summary(assignments) -> dict:
    """Count how many assigned fixes the latest scan has verified."""
    fixed = [a for a in assignments if a.status == "fixed"]
    return dict(
        assignments_by_key={a.issue_key: a for a in assignments if a.status != "fixed"},
        assignments_total=len(assignments), assignments_fixed=len(fixed),
        progress=round(len(fixed) / len(assignments) * 100) if assignments else None,
    )


@app.get("/scan/{scan_id}", response_class=HTMLResponse)
def scan_report(request: Request, scan_id: int):
    """Show one scan's report, with detail filtered by the viewer's role."""
    user = auth.require_user(request)
    with get_session() as db:
        r = _load_report(db, scan_id)
    r["issues"] = sorted(r["issues"], key=lambda i: -(i.debt_hours / max(i.fix_hours, 0.25)))
    top = r["issues"][:3]
    return render(request, "scan.html", **r, **_assignment_summary(r["assignments"]),
        top=top, role=user.role,
        quick_win_hours=round(sum(i.fix_hours for i in top), 1),
        quick_win_saves=round(sum(i.debt_hours for i in top), 1),
        max_file_hours=max((f.hours for f in r["files"]), default=0) or 1,
        cost=round(r["scan"].total_hours * HOURLY_RATE_SAR), rate=HOURLY_RATE_SAR)


@app.get("/api/scan/{scan_id}")
def scan_status(scan_id: int):
    """Report a scan's progress as JSON, for the page to poll while it runs."""
    with get_session() as db:
        scan = db.get(Scan, scan_id)
        if not scan:
            raise HTTPException(404)
        return {"status": scan.status, "error": scan.error}


# ---------------- assignments ----------------
@app.post("/assign")
def assign(request: Request, repo_id: int = Form(...), issue_key: str = Form(...),
           title: str = Form(...), assignee_id: int = Form(...), back: str = Form("/")):
    """Assign a finding to a developer. Leads only, enforced here on the server."""
    lead = auth.require_role(request, "lead")
    with get_session() as db:
        existing = db.exec(select(Assignment).where(Assignment.repo_id == repo_id,
                                                    Assignment.issue_key == issue_key,
                                                    Assignment.status != "fixed")).first()
        if existing:
            existing.assignee_id = assignee_id
            db.add(existing)
        else:
            db.add(Assignment(repo_id=repo_id, issue_key=issue_key, title=title,
                              assignee_id=assignee_id, assigned_by_id=lead.id))
        db.commit()
    return RedirectResponse(back, status_code=303)


@app.post("/assignment/{assignment_id}/start")
def start_task(request: Request, assignment_id: int):
    """Let a developer move their own assignment to in progress."""
    user = auth.require_user(request)
    with get_session() as db:
        a = db.get(Assignment, assignment_id)
        if not a or (a.assignee_id != user.id and user.role != "lead"):
            raise HTTPException(403)
        a.status = "in_progress"
        db.add(a); db.commit()
    return RedirectResponse("/tasks", status_code=303)


@app.get("/tasks", response_class=HTMLResponse)
def my_tasks(request: Request):
    """Show assignments: a developer's own, or all of them for a lead."""
    user = auth.require_user(request)
    with get_session() as db:
        q = select(Assignment).order_by(Assignment.created_at.desc())
        if user.role == "developer":
            q = q.where(Assignment.assignee_id == user.id)
        tasks = db.exec(q).all()
        repos = {r.id: r for r in db.exec(select(Repo)).all()}
        users = {u.id: u for u in db.exec(select(User)).all()}
    return render(request, "tasks.html", tasks=tasks, repos=repos, users=users)
