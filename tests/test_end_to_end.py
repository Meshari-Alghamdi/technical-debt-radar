"""Whole pipeline on the bundled sample project, then through the web app."""
from sqlmodel import select

from app.analyzer import deps
from app.analyzer.runner import run_scan
from app.models import FileResult, Issue, Repo, Scan, get_session
from tests.conftest import SAMPLE_PROJECT


def _scan(source):
    with get_session() as db:
        r = Repo(source=str(source), name="s"); db.add(r); db.commit(); db.refresh(r)
        s = Scan(repo_id=r.id); db.add(s); db.commit(); db.refresh(s)
        sid = s.id
    run_scan(sid, str(source))
    with get_session() as db:
        return db.get(Scan, sid)


def test_sample_project_scan_completes_with_a_grade(fresh_db, monkeypatch):
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)   # keep the test offline
    scan = _scan(SAMPLE_PROJECT)
    assert scan.status == "done", scan.error
    assert scan.language == "python"
    assert scan.files_scanned == 8
    assert scan.total_hours > 0
    assert scan.grade in "ABCDF"


def test_sample_project_finds_every_planted_problem(fresh_db, monkeypatch):
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    scan = _scan(SAMPLE_PROJECT)
    with get_session() as db:
        categories = {i.category for i in db.exec(select(Issue).where(Issue.scan_id == scan.id)).all()}
        files = {f.path: f for f in db.exec(select(FileResult).where(FileResult.scan_id == scan.id)).all()}

    assert {"complexity", "duplication", "testing"} <= categories
    assert files["shop/checkout.py"].max_complexity == 20        # process_order
    assert files["shop/checkout.py"].has_tests is False
    assert files["shop/tax.py"].has_tests is True
    assert files["shop/__init__.py"].has_tests is None       # never evaluated, not "passing"
    assert files["shop/checkout.py"].hours > files["shop/utils.py"].hours


def test_scan_on_folder_without_source_fails_cleanly(fresh_db, tmp_path):
    (tmp_path / "readme.md").write_text("nothing to analyze")
    scan = _scan(tmp_path)
    assert scan.status == "failed"
    assert "No Python or Java" in scan.error


def _wait(client, scan_url, tries=50):
    import time
    for _ in range(tries):
        if client.get("/api" + scan_url).json()["status"] in ("done", "failed"):
            return
        time.sleep(0.2)


def test_second_scan_of_same_repo_reuses_the_repo_row(dev_client, monkeypatch):
    client = dev_client
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    for _ in range(2):
        r = client.post("/scan", data={"source": str(SAMPLE_PROJECT)}, follow_redirects=False)
        assert r.status_code == 303
        _wait(client, r.headers["location"])
    with get_session() as db:
        assert len(db.exec(select(Repo)).all()) == 1
        assert len(db.exec(select(Scan)).all()) == 2


def test_web_pages_render(dev_client, monkeypatch):
    client = dev_client
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)
    assert client.get("/").status_code == 200

    r = client.post("/scan", data={"source": str(SAMPLE_PROJECT)}, follow_redirects=False)
    scan_url = r.headers["location"]
    _wait(client, scan_url)

    page = client.get(scan_url)
    assert page.status_code == 200
    assert "hours of technical debt" in page.text
    assert "Start here" in page.text
    assert "checkout.py" in page.text


def test_empty_source_is_rejected(dev_client):
    client = dev_client
    assert client.post("/scan", data={"source": "   "}).status_code == 400


def test_unknown_scan_is_404(dev_client):
    client = dev_client
    assert client.get("/scan/999").status_code == 404
