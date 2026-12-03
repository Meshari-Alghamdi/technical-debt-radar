"""Login, roles, assignment workflow, and tool-verified completion."""
import shutil
import time

from sqlmodel import select

from app.analyzer import deps
from app.models import Assignment, Repo, User, get_session
from tests.conftest import SAMPLE_PROJECT


def _scan_and_wait(client, source):
    r = client.post("/scan", data={"source": str(source)}, follow_redirects=False)
    url = r.headers["location"]
    for _ in range(50):
        if client.get("/api" + url).json()["status"] in ("done", "failed"):
            break
        time.sleep(0.2)
    return url


def test_anonymous_is_redirected_to_login(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_register_then_login_and_logout(client):
    client.post("/register", data={"username": "u1", "name": "U One", "password": "pw1234", "role": "developer"})
    assert "U One" in client.get("/").text
    client.get("/logout")
    assert client.get("/", follow_redirects=False).status_code == 303
    r = client.post("/login", data={"username": "u1", "password": "wrong"})
    assert "Wrong username" in r.text
    client.post("/login", data={"username": "u1", "password": "pw1234"})
    assert client.get("/").status_code == 200


def test_duplicate_username_is_rejected(client):
    client.post("/register", data={"username": "dup", "name": "A", "password": "pw1234", "role": "developer"})
    r = client.post("/register", data={"username": "dup", "name": "B", "password": "pw1234", "role": "lead"})
    assert "already taken" in r.text


def test_developer_sees_only_own_repos_but_lead_sees_all(dev_client, monkeypatch, tmp_path):
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    _scan_and_wait(dev_client, SAMPLE_PROJECT)
    # a second developer with a different repo
    from fastapi.testclient import TestClient
    from app.main import app
    other = TestClient(app)
    other.post("/register", data={"username": "d2", "name": "Dev Two", "password": "pw1234", "role": "developer"})
    copy = tmp_path / "zeta_repo"; shutil.copytree(SAMPLE_PROJECT, copy)
    _scan_and_wait(other, copy)

    assert "sample_project" in dev_client.get("/").text and "zeta_repo" not in dev_client.get("/").text
    lead = TestClient(app)
    lead.post("/register", data={"username": "l", "name": "Lead", "password": "pw1234", "role": "lead"})
    home = lead.get("/").text
    assert "sample_project" in home and "zeta_repo" in home


def test_only_lead_can_assign(dev_client, lead_client, manager_client, monkeypatch):
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    _scan_and_wait(dev_client, SAMPLE_PROJECT)
    with get_session() as db:
        repo = db.exec(select(Repo)).first()
        dev = db.exec(select(User).where(User.role == "developer")).first()
    data = {"repo_id": repo.id, "issue_key": "complexity:shop/checkout.py:process_order",
            "title": "Split process_order", "assignee_id": dev.id}
    assert dev_client.post("/assign", data=data).status_code == 403
    assert manager_client.post("/assign", data=data).status_code == 403
    assert lead_client.post("/assign", data=data, follow_redirects=False).status_code == 303
    with get_session() as db:
        assert len(db.exec(select(Assignment)).all()) == 1


def test_manager_report_hides_file_detail(dev_client, manager_client, monkeypatch):
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    url = _scan_and_wait(dev_client, SAMPLE_PROJECT)
    dev_page, mgr_page = dev_client.get(url).text, manager_client.get(url).text
    assert "Where the debt lives" in dev_page
    assert "Where the debt lives" not in mgr_page
    assert "hours of technical debt" in mgr_page          # the headline is still there


def test_rescan_marks_assignment_fixed_when_finding_disappears(dev_client, lead_client, monkeypatch, tmp_path):
    """The core of the workflow: the tool, not the developer, confirms the fix."""
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    work = tmp_path / "work"; shutil.copytree(SAMPLE_PROJECT, work)
    _scan_and_wait(dev_client, work)
    with get_session() as db:
        repo = db.exec(select(Repo)).first()
        dev = db.exec(select(User).where(User.role == "developer")).first()
    key = "complexity:shop/checkout.py:process_order"
    lead_client.post("/assign", data={"repo_id": repo.id, "issue_key": key, "title": "Split it", "assignee_id": dev.id})

    # developer "fixes" it: replace the complex function with a trivial one
    (work / "shop" / "checkout.py").write_text("def process_order(cart):\n    return cart.total\n")
    _scan_and_wait(dev_client, work)

    with get_session() as db:
        a = db.exec(select(Assignment)).one()
        assert a.status == "fixed"
        assert a.fixed_at is not None
    assert "fixed" in dev_client.get("/tasks").text


def test_rescan_keeps_assignment_open_when_finding_persists(dev_client, lead_client, monkeypatch, tmp_path):
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    work = tmp_path / "work"; shutil.copytree(SAMPLE_PROJECT, work)
    _scan_and_wait(dev_client, work)
    with get_session() as db:
        repo = db.exec(select(Repo)).first()
        dev = db.exec(select(User).where(User.role == "developer")).first()
    lead_client.post("/assign", data={"repo_id": repo.id, "issue_key": "complexity:shop/checkout.py:process_order",
                                      "title": "Split it", "assignee_id": dev.id})
    _scan_and_wait(dev_client, work)                       # nothing changed
    with get_session() as db:
        assert db.exec(select(Assignment)).one().status == "open"


def test_developer_can_start_own_task(dev_client, lead_client, monkeypatch):
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    _scan_and_wait(dev_client, SAMPLE_PROJECT)
    with get_session() as db:
        repo = db.exec(select(Repo)).first()
        dev = db.exec(select(User).where(User.role == "developer")).first()
    lead_client.post("/assign", data={"repo_id": repo.id, "issue_key": "testing:shop/checkout.py",
                                      "title": "Add tests", "assignee_id": dev.id})
    with get_session() as db:
        a_id = db.exec(select(Assignment)).one().id
    dev_client.post(f"/assignment/{a_id}/start")
    with get_session() as db:
        assert db.get(Assignment, a_id).status == "in_progress"
