"""Shared fixtures. Each test gets a fresh temporary SQLite database."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SAMPLE_PROJECT = ROOT / "sample_project"


@pytest.fixture()
def fresh_db(tmp_path, monkeypatch):
    """Point the app at a throwaway database so tests never touch debt_radar.db."""
    from sqlmodel import create_engine
    from app import models

    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(models, "engine", engine)
    models.init_db()
    return engine


@pytest.fixture()
def client(fresh_db):
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def _login_as(client, username, name, role):
    client.post("/register", data={"username": username, "name": name, "password": "pw1234", "role": role},
                follow_redirects=False)
    return client


@pytest.fixture()
def dev_client(fresh_db):
    from fastapi.testclient import TestClient
    from app.main import app
    return _login_as(TestClient(app), "dev", "Dana Developer", "developer")


@pytest.fixture()
def lead_client(fresh_db):
    from fastapi.testclient import TestClient
    from app.main import app
    return _login_as(TestClient(app), "lead", "Lina Lead", "lead")


@pytest.fixture()
def manager_client(fresh_db):
    from fastapi.testclient import TestClient
    from app.main import app
    return _login_as(TestClient(app), "mgr", "Mona Manager", "manager")
