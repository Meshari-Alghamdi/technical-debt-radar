"""Database tables. One Repo has many Scans; one Scan has many FileResults and Issues."""
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel, create_engine, Session

DB_URL = "sqlite:///debt_radar.db"
engine = create_engine(DB_URL, connect_args={"check_same_thread": False})


class User(SQLModel, table=True):
    """developer: fixes assigned findings · lead: assigns and prioritises · manager: reads grade, cost, trend."""
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    name: str
    password_hash: str
    role: str = "developer"                  # developer | lead | manager


class Repo(SQLModel, table=True):
    """A repository someone has scanned at least once."""
    id: Optional[int] = Field(default=None, primary_key=True)
    source: str = Field(index=True)          # git URL or local path
    name: str
    owner_id: Optional[int] = Field(default=None, foreign_key="user.id", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Scan(SQLModel, table=True):
    """One run of the analysis over a repository, with its totals and status."""
    id: Optional[int] = Field(default=None, primary_key=True)
    repo_id: int = Field(foreign_key="repo.id", index=True)
    status: str = "queued"                   # queued | running | done | failed
    error: Optional[str] = None
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: Optional[datetime] = None

    language: str = "python"
    notes: Optional[str] = None   # checks that could not run, shown in the report
    files_scanned: int = 0
    lines_of_code: int = 0
    grade: Optional[str] = None
    total_hours: float = 0.0
    complexity_hours: float = 0.0
    duplication_hours: float = 0.0
    dependency_hours: float = 0.0
    testing_hours: float = 0.0


class FileResult(SQLModel, table=True):
    """Per-file measurements for one scan."""
    id: Optional[int] = Field(default=None, primary_key=True)
    scan_id: int = Field(foreign_key="scan.id", index=True)
    path: str
    lines: int = 0
    max_complexity: int = 0
    complex_functions: int = 0
    duplicate_blocks: int = 0
    has_tests: Optional[bool] = None   # None = not evaluated (test file or __init__)
    hours: float = 0.0


class Issue(SQLModel, table=True):
    """A single actionable finding, with an estimated fix cost and debt saved."""
    id: Optional[int] = Field(default=None, primary_key=True)
    scan_id: int = Field(foreign_key="scan.id", index=True)
    category: str                            # complexity | duplication | dependency | testing
    key: str = Field(default="", index=True) # stable id across scans, e.g. "complexity:core/fines.py:calculate_fine"
    path: str
    line: Optional[int] = None
    title: str
    detail: str
    fix_hours: float = 0.0                   # estimated effort to fix
    debt_hours: float = 0.0                  # debt removed if fixed


class Assignment(SQLModel, table=True):
    """A finding handed to a developer. Status is verified by the next scan:
    if the finding's key no longer appears, the assignment is marked fixed automatically."""
    id: Optional[int] = Field(default=None, primary_key=True)
    repo_id: int = Field(foreign_key="repo.id", index=True)
    issue_key: str = Field(index=True)
    title: str
    assignee_id: int = Field(foreign_key="user.id", index=True)
    assigned_by_id: int = Field(foreign_key="user.id")
    status: str = "open"                     # open | in_progress | fixed
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    fixed_at: Optional[datetime] = None


def init_db() -> None:
    """Create the schema, then add any column the models have gained since."""
    SQLModel.metadata.create_all(engine)
    _add_missing_columns()


def _add_missing_columns() -> None:
    """Tiny migration: if the models gained a column since the DB file was created,
    add it instead of crashing. Keeps old debt_radar.db files usable after upgrades."""
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    with engine.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            existing = {c["name"] for c in inspector.get_columns(table.name)}
            for col in table.columns:
                if col.name not in existing:
                    col_type = col.type.compile(engine.dialect)
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col_type}'))


def get_session() -> Session:
    """Open a database session for the caller to use and close."""
    return Session(engine)
