# Karma Flow MCP Server — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Karma Flow MCP server — a Python MCP server backed by MongoDB exposing 3 read + 3 update + 1 search tools over a hierarchical index of all the user's projects.

**Architecture:** The MCP SDK (`FastMCP`) exposes 7 tools over stdio transport. All logic lives in plain, importable async functions in `tools.py` so tests can call them without the MCP client layer; `server.py` only registers those functions onto FastMCP. MongoDB is the single store of truth. Integration tests run against a real in-memory mongod via `pymongo-inmemory` (downloads the mongod binary on first run).

**Tech Stack:** Python 3.11+, `mcp` (FastMCP), `pymongo`, `pydantic` v2, `python-slugify`, pytest + pytest-asyncio + pymongo-inmemory, ruff.

**Spec:** `docs/SPECIFICATION.md` (ground truth for data model, tool contracts, SOPs).

---

## Conventions used by every task

- **TDD:** each task is Write test → run (see it FAIL) → implement → run (see it PASS) → commit.
- Run tests: `python -m pytest` from the repo root. Run a single test: `python -m pytest tests/test_x.py::test_y -v`.
- Lint: `python -m ruff check src tests` (no output = clean).
- The `db` fixture yields a real in-memory MongoDB database (`karma_flow_test`) with all indexes created. Fixtures (`mongod`, `db`) are synchronous; tests are async (pytest-asyncio `asyncio_mode = "auto"`).
- All tool functions return plain JSON-serializable dicts.
- Do not run the server (`python -m karma_flow.cli`) in tests — it blocks on stdio. The E2E task exercises the tool functions directly plus one registration smoke test.
- **If the private `_tool_manager` attribute in the registration smoke test does not exist in the installed `mcp` SDK version, read the installed SDK's test utilities (`mcp.shared.memory`, `ClientSession`) and adapt the smoke test to the current API.** Same for `pymongo_inmemory` if its API differs from the documented `Mongod()` / `get_connection()`.

---

## File Structure

```
karma-flow/
├── pyproject.toml                  # package metadata, deps, pytest + ruff config
├── src/karma_flow/
│   ├── __init__.py                 # version
│   ├── config.py                   # Mongo URI resolution + validation
│   ├── db.py                       # connect (fail fast), ensure_indexes, bootstrap
│   ├── errors.py                   # KarmaError / NotFoundError / InvalidInputError
│   ├── models.py                   # Pydantic: Project, Worklog, WorklogSection, BacklogEntry, Asset, CodeIndex
│   ├── index.py                    # hierarchy helpers: flatten/find/remove sections, section_dict
│   ├── tools.py                    # the 7 tool implementations (plain async functions)
│   ├── sync.py                     # filesystem scanner, projectType detection, asset sync
│   ├── worklog.py                  # worklog section + backlog mutations
│   ├── search.py                   # keyword search ($text) + snippet/ranking helpers
│   ├── server.py                   # FastMCP registration of the 7 tools
│   └── cli.py                      # entry point: config → connect → bootstrap → run(stdin/stdout)
└── tests/
    ├── conftest.py                 # mongod + db fixtures (pymongo-inmemory)
    ├── fixtures/
    │   ├── web-app/                # package.json, README, src/*.js, .env, node_modules/
    │   ├── cli-tool/               # pyproject.toml, README, src/cli_tool/main.py, tests/
    │   └── data-science/           # requirements.txt, README, notebooks/explore.ipynb
    ├── test_config.py
    ├── test_db.py
    ├── test_models.py
    ├── test_index.py
    ├── test_read_tools.py
    ├── test_sync.py
    ├── test_worklog.py
    ├── test_search.py
    ├── test_server.py
    └── test_e2e.py
```

---

## Phase 0 — Scaffold & Foundations

### Task 0.1: Lock the Python stack in the docs

**Files:**
- Modify: `docs/SPECIFICATION.md` (§5 assumption block, §18 item 1)
- Modify: `readme.md` (Getting started)

**Note:** This is applied in the same commit that adds this plan (the stack decision was confirmed before planning). Verify the changes are present; if they are, skip straight to the commit step.

- [ ] **Step 1: Verify** `docs/SPECIFICATION.md` §18 item 1 reads `**MCP server language = Python**`, §5 no longer names TypeScript, and `readme.md` lists Python/FastMCP/PyMongo.
- [ ] **Step 2: Fix if stale** — update any remaining TypeScript/Node references to Python.
- [ ] **Step 3: Commit**

```bash
git add docs/SPECIFICATION.md readme.md
git commit -m "docs: lock Python stack in spec and readme"
```

---

### Task 0.2: Python package scaffold

**Files:**
- Create: `pyproject.toml`
- Create: `src/karma_flow/__init__.py`
- Create: `.gitignore`

- [ ] **Step 1: Write the failing check** — the package does not exist yet, so importing it must fail:

Run: `python -c "import karma_flow"` (from the repo root with the editable install pending)
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "karma-flow-mcp"
version = "0.1.0"
description = "MCP server backed by MongoDB: read/update/search across all your projects"
requires-python = ">=3.11"
dependencies = [
  "mcp>=1.2",
  "pymongo>=4.6",
  "pydantic>=2.5",
  "python-slugify>=8.0",
]

[project.optional-dependencies]
dev = [
  "pytest>=8.0",
  "pytest-asyncio>=0.23",
  "pymongo-inmemory>=0.4",
  "ruff>=0.4",
]

[project.scripts]
karma-flow-mcp = "karma_flow.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
```

- [ ] **Step 3: Create `src/karma_flow/__init__.py`**

```python
__version__ = "0.1.0"
```

- [ ] **Step 4: Create `.gitignore`**

```
__pycache__/
*.pyc
.venv/
dist/
build/
*.egg-info/
.pytest_cache/
.ruff_cache/
```

- [ ] **Step 5: Install and verify**

Run: `python -m pip install -e ".[dev]"`
Then: `python -c "import karma_flow; print(karma_flow.__version__)"`
Expected: PASS, prints `0.1.0`.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml src/karma_flow/__init__.py .gitignore
git commit -m "chore: scaffold python package with deps and tool config"
```

---

### Task 0.3: Config module (Mongo URI resolution)

**Files:**
- Create: `src/karma_flow/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow.config import Config

DEFAULT_URI = "mongodb://localhost:27017/karma-flow"


def test_default_uri_when_env_unset(monkeypatch):
    monkeypatch.delenv("KARMA_FLOW_MONGODB_URI", raising=False)
    assert Config().mongodb_uri == DEFAULT_URI


def test_env_uri_wins(monkeypatch):
    monkeypatch.setenv("KARMA_FLOW_MONGODB_URI", "mongodb://localhost:27017/from_env")
    assert Config().mongodb_uri == "mongodb://localhost:27017/from_env"


def test_explicit_uri_wins(monkeypatch):
    monkeypatch.setenv("KARMA_FLOW_MONGODB_URI", "mongodb://localhost:27017/from_env")
    assert Config("mongodb://localhost:27017/explicit").mongodb_uri == "mongodb://localhost:27017/explicit"


def test_db_name_from_uri():
    assert Config("mongodb://localhost:27017/my_db").database_name == "my_db"


def test_db_name_default_when_absent():
    assert Config("mongodb://localhost:27017").database_name == "karma-flow"


def test_db_name_default_when_root():
    assert Config("mongodb://localhost:27017/?retryWrites=true").database_name == "karma-flow"


def test_invalid_uri_raises():
    try:
        Config("not-a-mongo-uri")
    except ValueError:
        return
    raise AssertionError("expected ValueError for invalid URI")
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: karma_flow.config`.

- [ ] **Step 3: Implement `src/karma_flow/config.py`**

```python
from __future__ import annotations

import os
from urllib.parse import urlparse

from pymongo.uri_parser import parse_uri

DEFAULT_MONGODB_URI = "mongodb://localhost:27017/karma-flow"
DEFAULT_DATABASE = "karma-flow"
ENV_MONGODB_URI = "KARMA_FLOW_MONGODB_URI"
SUPPORTED_SCHEMES = {"mongodb", "mongodb+srv"}


class Config:
    def __init__(self, mongodb_uri: str | None = None) -> None:
        raw = mongodb_uri or os.environ.get(ENV_MONGODB_URI) or DEFAULT_MONGODB_URI
        self.mongodb_uri = self._validate(raw)
        self.database_name = self._db_name(self.mongodb_uri)

    @staticmethod
    def _validate(uri: str) -> str:
        parsed = urlparse(uri)
        if parsed.scheme not in SUPPORTED_SCHEMES or not parsed.hostname:
            raise ValueError(f"Invalid MongoDB URI scheme/host: {uri!r}")
        parse_uri(uri, validate=True)
        return uri

    @staticmethod
    def _db_name(uri: str) -> str:
        path = urlparse(uri).path.lstrip("/")
        db = path.split("/")[0].split("?")[0]
        return db or DEFAULT_DATABASE
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_config.py -v`
Expected: PASS (6 passed).

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/config.py tests/test_config.py
git commit -m "feat: config module for mongodb uri resolution and validation"
```

---

### Task 0.4: Mongo bootstrap + test fixtures

**Files:**
- Create: `src/karma_flow/db.py`
- Create: `tests/conftest.py`
- Test: `tests/test_db.py`

- [ ] **Step 1: Write the failing test**

```python
import pytest

from karma_flow.db import bootstrap, connect, ensure_indexes


def test_ensure_indexes_creates_unique_and_text(db):
    info = db.projects.index_information()
    assert any(ix.get("unique") and ix["key"] == [("projectId", 1)] for ix in info.values())
    worklog_indexes = db.worklogs.index_information()
    assert any("text" in ", ".join(str(k) for k in ix.get("key", [])) for ix in worklog_indexes.values())


def test_bootstrap_creates_config_doc(db):
    bootstrap(db)
    cfg = db.config.find_one({"_id": "config"})
    assert cfg["schemaVersion"] == 1
    assert cfg["defaults"]["searchLimit"] == 20


def test_bootstrap_is_idempotent(db):
    bootstrap(db)
    bootstrap(db)
    assert db.config.count_documents({"_id": "config"}) == 1


def test_connect_fails_fast_on_unreachable():
    from karma_flow.config import Config

    with pytest.raises(ConnectionError):
        connect(Config("mongodb://127.0.0.1:1/nope"))
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_db.py -v`
Expected: FAIL — import errors for `db`/`conftest` fixtures.

- [ ] **Step 3: Implement `src/karma_flow/db.py`**

```python
from __future__ import annotations

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from .config import Config

TEXT_INDEXES = {
    "worklogs": [("title", "text"), ("sections.heading", "text"), ("sections.content", "text")],
    "backlogs": [("summary", "text"), ("details", "text"), ("tags", "text")],
    "assets": [("name", "text"), ("relPath", "text")],
    "code_index": [
        ("files.path", "text"),
        ("configFiles.content", "text"),
        ("docs.excerpt", "text"),
    ],
}


def connect(config: Config) -> MongoClient:
    try:
        client = MongoClient(config.mongodb_uri, serverSelectionTimeoutMS=3000)
        client.admin.command("ping")
        return client
    except PyMongoError as exc:
        raise ConnectionError(
            f"Cannot connect to MongoDB at {config.mongodb_uri}: {exc}"
        ) from exc


def ensure_indexes(db) -> None:
    db.projects.create_index([("projectId", 1)], unique=True)
    db.worklogs.create_index([("projectId", 1)], unique=True)
    db.backlogs.create_index([("projectId", 1), ("timestamp", -1)])
    db.assets.create_index([("projectId", 1)])
    db.code_index.create_index([("projectId", 1)], unique=True)
    for coll, fields in TEXT_INDEXES.items():
        db[coll].create_index(fields, name="text_index")


def bootstrap(db) -> None:
    ensure_indexes(db)
    db.config.update_one(
        {"_id": "config"},
        {"$setOnInsert": {
            "schemaVersion": 1,
            "registeredRoots": [],
            "defaults": {"worklogFormat": "html", "searchLimit": 20},
        }},
        upsert=True,
    )
```

- [ ] **Step 4: Implement `tests/conftest.py`**

```python
from __future__ import annotations

import pymongo_inmemory
import pytest

from karma_flow.db import ensure_indexes


@pytest.fixture(scope="session")
def mongod():
    mongo = pymongo_inmemory.Mongod()
    yield mongo
    mongo.stop()


@pytest.fixture()
def db(mongod):
    client = mongod.get_connection()
    test_db = client["karma_flow_test"]
    ensure_indexes(test_db)
    yield test_db
    client.drop_database("karma_flow_test")
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/test_db.py -v`
Expected: PASS (first run downloads the mongod binary, then all tests pass).

- [ ] **Step 6: Commit**

```bash
git add src/karma_flow/db.py tests/conftest.py tests/test_db.py
git commit -m "feat: mongodb bootstrap with indexes and test fixtures"
```

## Phase 1 — Data Model & Hierarchy Helpers

### Task 1.1: Pydantic models + error types

**Files:**
- Create: `src/karma_flow/errors.py`
- Create: `src/karma_flow/models.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: Write the failing test**

```python
import pytest
from pydantic import ValidationError

from karma_flow.errors import InvalidInputError, NotFoundError
from karma_flow.models import BacklogEntry, Worklog, WorklogSection


def test_worklog_with_nested_sections():
    wl = Worklog(projectId="p1", sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="uses jwt",
                       subSections=[WorklogSection(sectionId="implementation", heading="Impl")]),
    ])
    assert wl.sections[0].subSections[0].sectionId == "implementation"


def test_worklog_defaults():
    wl = Worklog(projectId="p1")
    assert wl.title == "work_log.html"
    assert wl.sourceFormat == "html"


def test_section_depth_limit_enforced():
    leaf = WorklogSection(sectionId="l", heading="leaf")
    for _ in range(6):
        leaf = WorklogSection(sectionId="w", heading="wrap", subSections=[leaf])
    with pytest.raises(ValidationError):
        Worklog(projectId="p1", sections=[leaf])


def test_backlog_entry_requires_type_and_summary():
    with pytest.raises(ValidationError):
        BacklogEntry(entryId="bl-p1-0001", projectId="p1", type="session")


def test_error_types_carry_codes():
    e = NotFoundError("nope")
    assert e.code == "not_found"
    i = InvalidInputError("bad")
    assert i.code == "invalid_input"
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_models.py -v`
Expected: FAIL — modules missing.

- [ ] **Step 3: Implement `src/karma_flow/errors.py`**

```python
from __future__ import annotations


class KarmaError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class NotFoundError(KarmaError):
    def __init__(self, message: str) -> None:
        super().__init__("not_found", message)


class InvalidInputError(KarmaError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_input", message)
```

- [ ] **Step 4: Implement `src/karma_flow/models.py`**

```python
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator

MAX_SECTION_DEPTH = 5


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WorklogSection(BaseModel):
    sectionId: str
    heading: str
    contentType: Literal["markdown", "html", "text"] = "markdown"
    content: str = ""
    order: int = 0
    subSections: list["WorklogSection"] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_depth(self) -> "WorklogSection":
        self._validate_depth(1)
        return self

    def _validate_depth(self, depth: int) -> None:
        if depth > MAX_SECTION_DEPTH:
            raise ValueError(f"WorklogSection nesting exceeds max depth {MAX_SECTION_DEPTH}")
        for sub in self.subSections:
            sub._validate_depth(depth + 1)


class Worklog(BaseModel):
    projectId: str
    title: str = "work_log.html"
    sourceFormat: Literal["html", "markdown"] = "html"
    updatedAt: datetime = Field(default_factory=utcnow)
    sections: list[WorklogSection] = Field(default_factory=list)


class BacklogEntry(BaseModel):
    entryId: str
    projectId: str
    timestamp: datetime = Field(default_factory=utcnow)
    type: Literal["session", "task", "note", "decision"]
    summary: str
    details: str = ""
    tags: list[str] = Field(default_factory=list)
    refs: list[dict] = Field(default_factory=list)


class Asset(BaseModel):
    assetId: str
    projectId: str
    name: str
    relPath: str
    type: Literal["image", "pdf", "diagram", "other"]
    mime: str
    sizeBytes: int
    sha256: str
    importedAt: datetime = Field(default_factory=utcnow)


class CodeFile(BaseModel):
    path: str
    language: str | None
    sizeBytes: int
    lastModified: datetime
    sha256: str


class CodeIndex(BaseModel):
    projectId: str
    rootPath: str
    builtAt: datetime = Field(default_factory=utcnow)
    files: list[CodeFile] = Field(default_factory=list)
    directories: list[dict] = Field(default_factory=list)
    configFiles: list[dict] = Field(default_factory=list)
    docs: list[dict] = Field(default_factory=list)


class Project(BaseModel):
    projectId: str
    name: str
    rootPath: str
    projectType: str | None = None
    techStack: list[str] = Field(default_factory=list)
    description: str = ""
    status: Literal["active", "archived"] = "active"
    createdAt: datetime = Field(default_factory=utcnow)
    lastSyncedAt: datetime = Field(default_factory=utcnow)
    stats: dict = Field(default_factory=dict)
    version: int = 1
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/test_models.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/karma_flow/errors.py src/karma_flow/models.py tests/test_models.py
git commit -m "feat: pydantic models and error types"
```

---

### Task 1.2: Hierarchy helpers (index.py)

**Files:**
- Create: `src/karma_flow/index.py`
- Test: `tests/test_index.py`

- [ ] **Step 1: Write the failing test**

```python
import pytest

from karma_flow.errors import NotFoundError
from karma_flow.index import asset_ref, find_section, flatten_sections, remove_section, section_dict
from karma_flow.models import Worklog, WorklogSection


def make_worklog():
    return Worklog(projectId="p1", sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="a",
                       subSections=[WorklogSection(sectionId="implementation", heading="Impl", content="b")]),
        WorklogSection(sectionId="setup", heading="Setup", content="c"),
    ])


def test_flatten_sections_returns_paths():
    wl = make_worklog()
    paths = [p for p, _ in flatten_sections(wl)]
    assert paths == [["solution"], ["solution", "implementation"], ["setup"]]


def test_find_section_by_path():
    wl = make_worklog()
    assert find_section(wl, ["solution", "implementation"]).content == "b"


def test_find_section_missing_raises_not_found():
    wl = make_worklog()
    with pytest.raises(NotFoundError):
        find_section(wl, ["solution", "nope"])


def test_remove_section_top_level():
    wl = make_worklog()
    remove_section(wl, ["setup"])
    assert [s.sectionId for s in wl.sections] == ["solution"]


def test_remove_section_nested():
    wl = make_worklog()
    remove_section(wl, ["solution", "implementation"])
    assert wl.sections[0].subSections == []


def test_section_dict_shape():
    wl = make_worklog()
    d = section_dict(wl.sections[0])
    assert d["sectionId"] == "solution"
    assert d["subSections"][0]["sectionId"] == "implementation"


def test_asset_ref():
    assert asset_ref("as-1") == "assets://as-1"
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_index.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `src/karma_flow/index.py`**

```python
from __future__ import annotations

from .errors import NotFoundError
from .models import Worklog, WorklogSection


def flatten_sections(worklog: Worklog) -> list[tuple[list[str], WorklogSection]]:
    out: list[tuple[list[str], WorklogSection]] = []

    def walk(sections: list[WorklogSection], prefix: list[str]) -> None:
        for section in sections:
            path = prefix + [section.sectionId]
            out.append((path, section))
            walk(section.subSections, path)

    walk(worklog.sections, [])
    return out


def find_section(worklog: Worklog, ids: list[str]) -> WorklogSection:
    if not ids:
        raise NotFoundError("Empty section path")
    current = worklog.sections
    section: WorklogSection | None = None
    for sid in ids:
        section = next((s for s in current if s.sectionId == sid), None)
        if section is None:
            raise NotFoundError(f"Section not found: {'/'.join(ids)}")
        current = section.subSections
    assert section is not None
    return section


def remove_section(worklog: Worklog, ids: list[str]) -> None:
    if not ids:
        raise NotFoundError("Empty section path")
    if len(ids) == 1:
        worklog.sections = [s for s in worklog.sections if s.sectionId != ids[0]]
        return
    parent = find_section(worklog, ids[:-1])
    parent.subSections = [s for s in parent.subSections if s.sectionId != ids[-1]]


def section_dict(section: WorklogSection) -> dict:
    return {
        "sectionId": section.sectionId,
        "heading": section.heading,
        "contentType": section.contentType,
        "content": section.content,
        "order": section.order,
        "subSections": [section_dict(s) for s in section.subSections],
    }


def section_location(ids: list[str]) -> str:
    return "sections/" + "/".join(ids)


def asset_ref(asset_id: str) -> str:
    return f"assets://{asset_id}"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_index.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/index.py tests/test_index.py
git commit -m "feat: hierarchy helpers for worklog section traversal"
```

---

## Phase 2 — Read Tools

### Task 2.1: `list_projects`

**Files:**
- Create: `src/karma_flow/tools.py`
- Test: `tests/test_read_tools.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow import tools
from karma_flow.models import Project


def _seed(db, project_id="billing-service", ptype=None):
    db.projects.insert_one(Project(
        projectId=project_id, name="Billing Service", rootPath="/tmp/billing",
        projectType=ptype, techStack=["python"],
    ).model_dump())


async def test_list_projects_empty(db):
    result = await tools.list_projects(db)
    assert result == {"projects": []}


async def test_list_projects_returns_seeded(db):
    _seed(db)
    result = await tools.list_projects(db)
    assert result["projects"][0]["projectId"] == "billing-service"
    assert result["projects"][0]["name"] == "Billing Service"


async def test_list_projects_filters_by_status(db):
    _seed(db)
    db.projects.update_one({"projectId": "billing-service"}, {"$set": {"status": "archived"}})
    assert await tools.list_projects(db, status="active") == {"projects": []}
    archived = await tools.list_projects(db, status="archived")
    assert len(archived["projects"]) == 1


async def test_list_projects_filters_by_project_type(db):
    _seed(db, ptype="web-app")
    assert await tools.list_projects(db, project_type="cli") == {"projects": []}
    result = await tools.list_projects(db, project_type="web-app")
    assert len(result["projects"]) == 1
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_read_tools.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `list_projects` in `src/karma_flow/tools.py`** (only the imports this function uses; imports grow in Tasks 2.2/2.3)

```python
from __future__ import annotations

from pymongo.database import Database


def _iso(value) -> str | None:
    return value.isoformat() if value else None


async def list_projects(
    db: Database, status: str | None = None, project_type: str | None = None
) -> dict:
    query: dict = {}
    if status:
        query["status"] = status
    if project_type:
        query["projectType"] = project_type
    projects = [
        {
            "projectId": p["projectId"],
            "name": p["name"],
            "projectType": p.get("projectType"),
            "techStack": p.get("techStack", []),
            "status": p.get("status"),
            "lastSyncedAt": _iso(p.get("lastSyncedAt")),
            "stats": p.get("stats", {}),
        }
        for p in db.projects.find(query).sort("name", 1)
    ]
    return {"projects": projects}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_read_tools.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/tools.py tests/test_read_tools.py
git commit -m "feat: list_projects read tool"
```

---

### Task 2.2: `read_project_index`

**Files:**
- Modify: `src/karma_flow/tools.py`
- Test: `tests/test_read_tools.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow import tools
from karma_flow.models import Asset, CodeIndex, Project, Worklog, WorklogSection


def _seed_full(db):
    pid = "billing-service"
    db.projects.insert_one(Project(projectId=pid, name="Billing Service", rootPath="/tmp/billing",
                                   techStack=["python"]).model_dump())
    db.worklogs.insert_one(Worklog(projectId=pid, sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="jwt"),
        WorklogSection(sectionId="setup", heading="Setup"),
    ]).model_dump())
    db.assets.insert_one(Asset(assetId="as-1", projectId=pid, name="diagram.png",
                               relPath="worklog/assets/diagram.png", type="image",
                               mime="image/png", sizeBytes=10, sha256="a" * 64).model_dump())
    db.backlogs.insert_one({"projectId": pid, "entryId": "bl-billing-service-0001",
                            "timestamp": None, "type": "session", "summary": "x"})
    db.code_index.insert_one(CodeIndex(projectId=pid, rootPath="/tmp/billing", files=[
        {"path": "src/a.py", "language": "python", "sizeBytes": 1,
         "lastModified": None, "sha256": "b" * 64},
        {"path": "src/b.py", "language": "python", "sizeBytes": 1,
         "lastModified": None, "sha256": "c" * 64},
    ]).model_dump())


async def test_read_project_index_shape(db):
    _seed_full(db)
    idx = await tools.read_project_index(db, "billing-service")
    assert idx["project"]["name"] == "Billing Service"
    assert idx["worklog"]["sectionTree"][0]["sectionId"] == "solution"
    assert idx["assets"] == [{"assetId": "as-1", "name": "diagram.png", "type": "image"}]
    assert idx["backlog"]["entryCount"] == 1
    assert idx["code"] == {"fileCount": 2, "languages": ["python"]}


async def test_read_project_index_unknown_project(db):
    try:
        await tools.read_project_index(db, "nope")
    except Exception as exc:
        assert getattr(exc, "code", None) == "not_found"
        return
    raise AssertionError("expected NotFoundError")
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_read_tools.py -v`
Expected: FAIL — `read_project_index` not implemented.

- [ ] **Step 3: Implement `read_project_index` in `tools.py`**

```python
def _section_tree(section) -> dict:
    return {
        "sectionId": section.sectionId,
        "heading": section.heading,
        "subSections": [_section_tree(s) for s in section.subSections],
    }


async def read_project_index(db: Database, project_id: str) -> dict:
    project = db.projects.find_one({"projectId": project_id})
    if project is None:
        raise NotFoundError(f"Project not found: {project_id}")
    worklog = db.worklogs.find_one({"projectId": project_id})
    tree = []
    if worklog:
        wl = Worklog(**worklog)
        tree = [_section_tree(s) for s in wl.sections]
    entry_count = db.backlogs.count_documents({"projectId": project_id})
    assets = [
        {"assetId": a["assetId"], "name": a["name"], "type": a["type"]}
        for a in db.assets.find({"projectId": project_id}).sort("name", 1)
    ]
    code = db.code_index.find_one({"projectId": project_id})
    code_summary = None
    if code:
        langs: dict[str, int] = {}
        for f in code.get("files", []):
            lang = f.get("language")
            langs[lang] = langs.get(lang, 0) + 1
        code_summary = {
            "fileCount": len(code.get("files", [])),
            "languages": sorted(lang for lang in langs if lang),
        }
    return {
        "project": {
            "projectId": project["projectId"],
            "name": project["name"],
            "techStack": project.get("techStack", []),
            "lastSyncedAt": _iso(project.get("lastSyncedAt")),
        },
        "worklog": {"sectionTree": tree},
        "backlog": {"recentEntries": 10, "entryCount": entry_count},
        "assets": assets,
        "code": code_summary,
    }
```

(Add imports: `from .errors import NotFoundError` and `from .models import Worklog`.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_read_tools.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/tools.py tests/test_read_tools.py
git commit -m "feat: read_project_index read tool"
```

---

### Task 2.3: `read_worklog`

**Files:**
- Modify: `src/karma_flow/tools.py`
- Test: `tests/test_read_tools.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow import tools
from karma_flow.models import Worklog, WorklogSection


def _seed_wl(db, pid="billing-service"):
    db.worklogs.insert_one(Worklog(projectId=pid, sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="uses jwt",
                       subSections=[WorklogSection(sectionId="implementation", heading="Impl", content="jwt rotation")]),
        WorklogSection(sectionId="setup", heading="Setup", content="pip install"),
    ]).model_dump())


async def test_read_worklog_full(db):
    _seed_wl(db)
    doc = await tools.read_worklog(db, "billing-service")
    assert doc["title"] == "work_log.html"
    assert [s["sectionId"] for s in doc["sections"]] == ["solution", "setup"]


async def test_read_worklog_by_section(db):
    _seed_wl(db)
    sec = await tools.read_worklog(db, "billing-service", section_id="setup")
    assert sec["content"] == "pip install"


async def test_read_worklog_by_subsection_path(db):
    _seed_wl(db)
    sec = await tools.read_worklog(db, "billing-service", section_id="solution",
                                   subsection_path="implementation")
    assert sec["content"] == "jwt rotation"


async def test_read_worklog_unknown_project(db):
    try:
        await tools.read_worklog(db, "nope")
    except Exception as exc:
        assert getattr(exc, "code", None) == "not_found"
        return
    raise AssertionError("expected NotFoundError")
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_read_tools.py -v`
Expected: FAIL — `read_worklog` missing.

- [ ] **Step 3: Implement `read_worklog` in `tools.py`**

```python
async def read_worklog(
    db: Database,
    project_id: str,
    section_id: str | None = None,
    subsection_path: str | None = None,
) -> dict:
    doc = db.worklogs.find_one({"projectId": project_id})
    if doc is None:
        raise NotFoundError(f"No work log for project: {project_id}")
    wl = Worklog(**doc)
    if section_id is None:
        return {
            "projectId": project_id,
            "title": wl.title,
            "updatedAt": _iso(wl.updatedAt),
            "sections": [section_dict(s) for s in wl.sections],
        }
    ids = [section_id]
    if subsection_path:
        ids += [part for part in subsection_path.split("/") if part]
    section = find_section(wl, ids)
    return section_dict(section)
```

(Add imports: `from .index import find_section, section_dict`.)

- [ ] **Step 4: Run tests to verify they pass, then the whole suite + lint**

```bash
python -m pytest -q
python -m ruff check src tests
```

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/tools.py tests/test_read_tools.py
git commit -m "feat: read_worklog read tool"
```

## Phase 3 — Update Tools

### Task 3.1: Project fixtures + filesystem scanner

**Files:**
- Create: `tests/fixtures/web-app/*`, `tests/fixtures/cli-tool/*`, `tests/fixtures/data-science/*`
- Create: `src/karma_flow/sync.py` (scanner part)
- Test: `tests/test_sync.py`

- [ ] **Step 1: Create fixture repositories** (committed under `tests/fixtures/`)

`tests/fixtures/web-app/package.json`:
```json
{ "name": "web-app", "scripts": {} }
```
`tests/fixtures/web-app/README.md`:
```markdown
# Web App
A sample web application used to test karma-flow sync.
```
`tests/fixtures/web-app/src/index.js`:
```javascript
console.log('web app entry');
```
`tests/fixtures/web-app/src/auth.js`:
```javascript
// auth placeholder
function authenticate() { return true; }
```
`tests/fixtures/web-app/.env`:
```
SECRET=should-not-be-indexed
```
`tests/fixtures/web-app/node_modules/placeholder.js`:
```javascript
// should be excluded
```

`tests/fixtures/cli-tool/pyproject.toml`:
```toml
[project]
name = "cli-tool"
```
`tests/fixtures/cli-tool/README.md`:
```markdown
# CLI Tool
A sample command line utility.
```
`tests/fixtures/cli-tool/src/cli_tool/main.py`:
```python
def main():
    print("hello")
```
`tests/fixtures/cli-tool/tests/test_main.py`:
```python
def test_main():
    assert True
```

`tests/fixtures/data-science/requirements.txt`:
```
pandas
numpy
```
`tests/fixtures/data-science/README.md`:
```markdown
# DS Project
Notebook exploration of widget data.
```
`tests/fixtures/data-science/notebooks/explore.ipynb`:
```json
{"cells":[{"cell_type":"markdown","metadata":{},"source":["# Explore widget data"]},{"cell_type":"code","execution_count":null,"metadata":{},"outputs":[],"source":["import pandas as pd"]}],"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"}},"nbformat":4,"nbformat_minor":4}
```

- [ ] **Step 2: Write the failing test for the scanner**

```python
from pathlib import Path

from karma_flow.sync import scan_tree

FIXTURES = Path(__file__).parent / "fixtures"


def test_scan_tree_web_app_excludes_env_and_node_modules():
    idx = scan_tree(FIXTURES / "web-app")
    paths = [f["path"] for f in idx.files]
    assert "src/index.js" in paths
    assert "src/auth.js" in paths
    assert not any(".env" in p for p in paths)
    assert not any("node_modules" in p for p in paths)
    assert idx.configFiles[0]["path"] == "package.json"
    assert any(d["path"] == "README.md" for d in idx.docs)


def test_scan_tree_language_detection():
    idx = scan_tree(FIXTURES / "web-app")
    langs = {f["path"]: f["language"] for f in idx.files}
    assert langs["src/auth.js"] == "javascript"


def test_scan_tree_has_checksums_and_sizes():
    idx = scan_tree(FIXTURES / "cli-tool")
    f = next(x for x in idx.files if x["path"].endswith("main.py"))
    assert len(f["sha256"]) == 64
    assert f["sizeBytes"] > 0


def test_scan_tree_rejects_missing_dir(tmp_path):
    import pytest

    from karma_flow.errors import InvalidInputError

    with pytest.raises(InvalidInputError):
        scan_tree(tmp_path / "does-not-exist")


def test_scan_tree_records_directories():
    idx = scan_tree(FIXTURES / "web-app")
    assert {"path": "src", "depth": 1} in idx.directories
```

- [ ] **Step 3: Run to verify it fails**

Run: `python -m pytest tests/test_sync.py -v`
Expected: FAIL — `sync` module missing.

- [ ] **Step 4: Implement the scanner in `src/karma_flow/sync.py`**

```python
from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path

from .errors import InvalidInputError
from .models import CodeIndex

EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "build", "dist", "out", "venv",
    ".venv", ".env", ".next", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".idea", ".vscode", ".tox", ".cache", "target", ".ipynb_checkpoints",
}
MAX_FILES = 20_000
MAX_READ_BYTES = 256 * 1024

LANG_BY_EXT = {
    ".py": "python", ".js": "javascript", ".ts": "typescript", ".tsx": "typescript",
    ".jsx": "javascript", ".go": "go", ".rs": "rust", ".java": "java",
    ".c": "c", ".h": "c", ".cpp": "cpp", ".hpp": "cpp", ".cs": "csharp",
    ".rb": "ruby", ".php": "php", ".swift": "swift", ".kt": "kotlin",
    ".sql": "sql", ".html": "html", ".css": "css", ".scss": "scss",
    ".json": "json", ".yaml": "yaml", ".yml": "yaml", ".toml": "toml",
    ".md": "markdown", ".ipynb": "jupyter", ".sh": "shell", ".zsh": "shell",
    ".bash": "shell", ".vue": "vue", ".svelte": "svelte", ".dart": "dart",
    ".ex": "elixir",
}

CONFIG_FILES = {
    "package.json", "pyproject.toml", "Cargo.toml", "go.mod", "requirements.txt",
    "Pipfile", "pom.xml", "build.gradle", "composer.json", "Gemfile",
    "Dockerfile", "docker-compose.yml", "Makefile", "tsconfig.json",
    ".env.example", "setup.cfg", "manage.py", "vite.config.js", "vite.config.ts",
    "next.config.js", "next.config.ts",
}

DOC_FILES = {
    "README.md", "README.rst", "README", "readme.md", "readme.rst",
    "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE", "LICENSE.md",
}
DOC_DIRS = {"docs", "doc"}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_small(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    return data[:MAX_READ_BYTES].decode("utf-8", errors="replace")


def scan_tree(root: Path) -> CodeIndex:
    root = root.resolve()
    if not root.is_dir():
        raise InvalidInputError(f"Path is not a directory: {root}")
    files: list[dict] = []
    directories: list[dict] = []
    config_files: list[dict] = []
    docs: list[dict] = []
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        rel_dir = Path(dirpath).relative_to(root)
        for d in dirnames:
            directories.append({"path": str(rel_dir / d), "depth": len(rel_dir.parts) + 1})
        for name in sorted(filenames):
            if seen >= MAX_FILES:
                break
            full = Path(dirpath, name)
            rel = str(full.relative_to(root))
            if name.startswith(".env") and name not in CONFIG_FILES:
                continue
            if name in CONFIG_FILES:
                config_files.append({"path": rel, "content": _read_small(full)})
                continue
            rel_parent = str(rel_dir)
            is_doc = name in DOC_FILES or (
                rel_parent in DOC_DIRS and full.suffix.lower() in {".md", ".rst", ".txt"}
            )
            if is_doc:
                docs.append({"path": rel, "excerpt": _read_small(full)[:2000]})
                continue
            try:
                stat = full.stat()
            except OSError:
                continue
            files.append({
                "path": rel,
                "language": LANG_BY_EXT.get(full.suffix.lower()),
                "sizeBytes": stat.st_size,
                "lastModified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                "sha256": _sha256(full),
            })
            seen += 1
    return CodeIndex(
        projectId="placeholder",
        rootPath=str(root),
        files=files,
        directories=directories,
        configFiles=config_files,
        docs=docs,
    )
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/test_sync.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add tests/fixtures src/karma_flow/sync.py tests/test_sync.py
git commit -m "feat: filesystem scanner with exclusions and fixtures"
```

---

### Task 3.2: Project-type detection

**Files:**
- Modify: `src/karma_flow/sync.py`
- Test: `tests/test_sync.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow.sync import detect_project_type, scan_tree


def test_detect_project_type_web_app():
    idx = scan_tree(FIXTURES / "web-app")
    assert detect_project_type(idx.files, idx.configFiles) == "web-app"


def test_detect_project_type_cli():
    idx = scan_tree(FIXTURES / "cli-tool")
    assert detect_project_type(idx.files, idx.configFiles) == "cli"


def test_detect_project_type_data_science():
    idx = scan_tree(FIXTURES / "data-science")
    assert detect_project_type(idx.files, idx.configFiles) == "data-science"


def test_detect_project_type_unknown():
    idx = scan_tree(FIXTURES / "cli-tool")
    idx.files = []
    idx.configFiles = []
    assert detect_project_type(idx.files, idx.configFiles) is None
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_sync.py -v`
Expected: FAIL — `detect_project_type` missing.

- [ ] **Step 3: Implement `detect_project_type` in `sync.py`**

```python
def detect_project_type(files: list[dict], config_files: list[dict]) -> str | None:
    names = {c["path"].split("/")[-1] for c in config_files}
    names |= {f["path"].split("/")[-1] for f in files}
    if "package.json" in names or any(
        n in names for n in ("next.config.js", "next.config.ts", "vite.config.js", "vite.config.ts")
    ):
        return "web-app"
    has_py = any(n in names for n in ("pyproject.toml", "requirements.txt", "Pipfile", "setup.py"))
    has_nb = any(f["path"].endswith(".ipynb") for f in files)
    if has_py:
        return "data-science" if has_nb else "cli"
    if any(n in names for n in ("Cargo.toml", "go.mod", "Makefile")):
        return "cli"
    return None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_sync.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/sync.py tests/test_sync.py
git commit -m "feat: project-type detection heuristics"
```

---

### Task 3.3: Asset sync

**Files:**
- Modify: `src/karma_flow/sync.py`
- Test: `tests/test_sync.py`

- [ ] **Step 1: Write the failing test**

```python
import shutil

from karma_flow.sync import sync_assets

ASSET_DIR = "worklog/assets"


def _make_assets(root):
    (root / ASSET_DIR).mkdir(parents=True, exist_ok=True)
    (root / ASSET_DIR / "diagram.png").write_bytes(b"\x89PNG fake")
    (root / ASSET_DIR / "notes.pdf").write_bytes(b"%PDF fake")


def test_sync_assets_indexes_files(db, tmp_path):
    _make_assets(tmp_path)
    result = sync_assets(db, "p1", tmp_path)
    assert len(result) == 2
    assert {a["name"] for a in result} == {"diagram.png", "notes.pdf"}
    assert db.assets.count_documents({"projectId": "p1"}) == 2


def test_sync_assets_is_idempotent(db, tmp_path):
    _make_assets(tmp_path)
    sync_assets(db, "p1", tmp_path)
    sync_assets(db, "p1", tmp_path)
    assert db.assets.count_documents({"projectId": "p1"}) == 2


def test_sync_assets_removes_stale(db, tmp_path):
    _make_assets(tmp_path)
    sync_assets(db, "p1", tmp_path)
    (tmp_path / ASSET_DIR / "diagram.png").unlink()
    sync_assets(db, "p1", tmp_path)
    names = {a["name"] for a in db.assets.find({"projectId": "p1"})}
    assert names == {"notes.pdf"}
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_sync.py -v`
Expected: FAIL — `sync_assets` missing.

- [ ] **Step 3: Implement `sync_assets` in `sync.py`**

```python
import mimetypes

ASSET_DIR = "worklog/assets"
ASSET_TYPE_BY_EXT = {
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image",
    ".svg": "image", ".webp": "image", ".pdf": "pdf",
}


def sync_assets(db, project_id: str, root: Path) -> list[dict]:
    asset_root = root / ASSET_DIR
    existing = {a["sha256"] for a in db.assets.find({"projectId": project_id})}
    seen: set[str] = set()
    upserted: list[dict] = []
    if asset_root.is_dir():
        for path in asset_root.rglob("*"):
            if not path.is_file():
                continue
            rel = str(path.relative_to(root))
            digest = _sha256(path)
            seen.add(digest)
            mime, _ = mimetypes.guess_type(path.name)
            asset = {
                "assetId": f"{project_id}-{digest[:8]}",
                "projectId": project_id,
                "name": path.name,
                "relPath": rel,
                "type": ASSET_TYPE_BY_EXT.get(path.suffix.lower(), "other"),
                "mime": mime or "application/octet-stream",
                "sizeBytes": path.stat().st_size,
                "sha256": digest,
                "importedAt": utcnow(),
            }
            db.assets.update_one(
                {"projectId": project_id, "sha256": digest}, {"$set": asset}, upsert=True
            )
            upserted.append(asset)
    stale = existing - seen
    if stale:
        db.assets.delete_many({"projectId": project_id, "sha256": {"$in": list(stale)}})
    return upserted
```

(Add imports `import mimetypes` and `from .models import utcnow`.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_sync.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/sync.py tests/test_sync.py
git commit -m "feat: asset indexing and stale-asset cleanup"
```

---

### Task 3.4: `sync_project` orchestrator

**Files:**
- Modify: `src/karma_flow/sync.py`
- Modify: `src/karma_flow/tools.py`
- Test: `tests/test_sync.py`

- [ ] **Step 1: Write the failing test**

```python
import shutil

from karma_flow import tools
from karma_flow.sync import scan_tree


async def test_sync_project_creates_project(db, tmp_path):
    root = tmp_path / "web-app"
    shutil.copytree(FIXTURES / "web-app", root)
    result = await tools.sync_project(db, str(root))
    assert result["projectId"] == "web-app"
    assert result["action"] == "created"
    assert result["filesScanned"] == 2
    assert result["projectType"] == "web-app"
    doc = db.projects.find_one({"projectId": "web-app"})
    assert doc["version"] == 1
    assert "python" not in doc["techStack"]
    assert "javascript" in doc["techStack"]
    assert db.code_index.count_documents({"projectId": "web-app"}) == 1


async def test_sync_project_is_idempotent_and_bumps_version(db, tmp_path):
    root = tmp_path / "cli-tool"
    shutil.copytree(FIXTURES / "cli-tool", root)
    await tools.sync_project(db, str(root))
    second = await tools.sync_project(db, str(root))
    assert second["action"] == "updated"
    assert db.projects.find_one({"projectId": "cli-tool"})["version"] == 2
    assert db.code_index.count_documents({"projectId": "cli-tool"}) == 1


async def test_sync_project_rejects_bad_path(db):
    try:
        await tools.sync_project(db, "/does/not/exist")
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
        return
    raise AssertionError("expected InvalidInputError")
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_sync.py -v`
Expected: FAIL — `tools.sync_project` missing.

- [ ] **Step 3: Implement `sync_project` in `tools.py`**

```python
async def sync_project(
    db: Database,
    path: str,
    project_id: str | None = None,
    project_name: str | None = None,
    project_type: str | None = None,
) -> dict:
    root = Path(path).resolve()
    if not root.is_dir():
        raise InvalidInputError(f"Path is not a directory: {path}")
    slug = project_id or slugify(root.name)
    existing = db.projects.find_one({"projectId": slug})
    code_index = scan_tree(root)
    ptype = project_type or detect_project_type(code_index.files, code_index.configFiles)
    description = ""
    for d in code_index.docs:
        if "README" in d["path"].upper():
            description = d["excerpt"].strip().split("\n")[0]
            break
    tech_stack = sorted({f["language"] for f in code_index.files if f["language"]})
    now = utcnow()
    if existing is None:
        project = Project(projectId=slug, name=project_name or root.name,
                          rootPath=str(root), projectType=ptype,
                          techStack=tech_stack, description=description, version=1)
        db.projects.insert_one(project.model_dump())
        action = "created"
    else:
        db.projects.update_one(
            {"projectId": slug},
            {"$set": {
                "name": project_name or existing["name"],
                "rootPath": str(root),
                "projectType": ptype,
                "techStack": tech_stack,
                "description": description or existing.get("description", ""),
                "lastSyncedAt": now,
            }, "$inc": {"version": 1}},
        )
        action = "updated"
    code_doc = code_index.model_dump()
    code_doc["projectId"] = slug
    db.code_index.replace_one({"projectId": slug}, code_doc, upsert=True)
    assets = sync_assets(db, slug, root)
    stats = {
        "fileCount": len(code_index.files),
        "assetCount": len(assets),
        "worklogSectionCount": db.worklogs.count_documents({"projectId": slug}),
    }
    db.projects.update_one({"projectId": slug}, {"$set": {"stats": stats}})
    return {"projectId": slug, "action": action, "filesScanned": len(code_index.files),
            "assetCount": len(assets), "projectType": ptype}
```

(Add imports: `from pathlib import Path`, `from slugify import slugify`, `from .errors import InvalidInputError`, `from .models import Project, utcnow`, `from .sync import detect_project_type, scan_tree, sync_assets`.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_sync.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/sync.py src/karma_flow/tools.py tests/test_sync.py
git commit -m "feat: sync_project orchestrator with idempotent upsert"
```

---

### Task 3.5: `update_worklog` — sections

**Files:**
- Create: `src/karma_flow/worklog.py`
- Modify: `src/karma_flow/tools.py`
- Test: `tests/test_worklog.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow import tools
from karma_flow.models import Worklog, WorklogSection


def _seed_wl(db, pid="p1"):
    db.worklogs.insert_one(Worklog(projectId=pid, sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="old",
                       subSections=[WorklogSection(sectionId="implementation", heading="Impl", content="x")]),
    ]).model_dump())


async def test_append_section(db):
    _seed_wl(db)
    result = await tools.update_worklog(db, "p1", "append_section", None,
                                        {"sectionId": "setup", "heading": "Setup", "content": "pip install"})
    assert result["ok"]
    doc = db.worklogs.find_one({"projectId": "p1"})
    assert [s["sectionId"] for s in doc["sections"]] == ["solution", "setup"]


async def test_update_section_content(db):
    _seed_wl(db)
    await tools.update_worklog(db, "p1", "update_section", {"sectionId": "solution"},
                               {"content": "new"})
    doc = db.worklogs.find_one({"projectId": "p1"})
    assert doc["sections"][0]["content"] == "new"


async def test_update_nested_subsection(db):
    _seed_wl(db)
    await tools.update_worklog(db, "p1", "update_section",
                               {"sectionId": "solution", "subsectionPath": "implementation"},
                               {"content": "y"})
    doc = db.worklogs.find_one({"projectId": "p1"})
    assert doc["sections"][0]["subSections"][0]["content"] == "y"


async def test_delete_section(db):
    _seed_wl(db)
    await tools.update_worklog(db, "p1", "delete_section", {"sectionId": "solution"}, None)
    doc = db.worklogs.find_one({"projectId": "p1"})
    assert doc["sections"] == []


async def test_update_unknown_action(db):
    _seed_wl(db)
    try:
        await tools.update_worklog(db, "p1", "bogus", None, None)
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
        return
    raise AssertionError("expected InvalidInputError")


async def test_update_worklog_creates_missing_log(db):
    result = await tools.update_worklog(db, "p1", "append_section", None,
                                        {"sectionId": "setup", "heading": "Setup"})
    assert result["ok"]
    assert db.worklogs.count_documents({"projectId": "p1"}) == 1
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_worklog.py -v`
Expected: FAIL — `worklog` module missing.

- [ ] **Step 3: Implement `src/karma_flow/worklog.py`** (section operations; backlog ops in Task 3.6)

```python
from __future__ import annotations

from pymongo.database import Database

from .errors import InvalidInputError, NotFoundError
from .index import find_section, remove_section
from .models import Worklog, WorklogSection, utcnow


def get_worklog(db: Database, project_id: str) -> Worklog:
    doc = db.worklogs.find_one({"projectId": project_id})
    if doc is None:
        return Worklog(projectId=project_id)
    return Worklog(**doc)


def save_worklog(db: Database, wl: Worklog) -> None:
    wl.updatedAt = utcnow()
    db.worklogs.replace_one({"projectId": wl.projectId}, wl.model_dump(), upsert=True)


def mutate_sections(db: Database, project_id: str, action: str,
                    target: dict, payload: dict) -> dict:
    wl = get_worklog(db, project_id)
    if action == "append_section":
        section = WorklogSection(
            sectionId=payload["sectionId"],
            heading=payload.get("heading", payload["sectionId"]),
            contentType=payload.get("contentType", "markdown"),
            content=payload.get("content", ""),
        )
        wl.sections.append(section)
    elif action == "update_section":
        ids = [target["sectionId"]]
        if target.get("subsectionPath"):
            ids += [p for p in target["subsectionPath"].split("/") if p]
        section = find_section(wl, ids)
        if "heading" in payload:
            section.heading = payload["heading"]
        if "content" in payload:
            section.content = payload["content"]
        if "contentType" in payload:
            section.contentType = payload["contentType"]
    elif action == "delete_section":
        ids = [target["sectionId"]]
        if target.get("subsectionPath"):
            ids += [p for p in target["subsectionPath"].split("/") if p]
        remove_section(wl, ids)
    else:
        raise InvalidInputError(f"Unknown section action: {action}")
    save_worklog(db, wl)
    return {"ok": True, "updatedAt": wl.updatedAt.isoformat()}
```

- [ ] **Step 4: Add the `update_worklog` dispatch to `tools.py`**

```python
async def update_worklog(
    db: Database, project_id: str, action: str,
    target: dict | None = None, payload: dict | None = None,
) -> dict:
    target = target or {}
    payload = payload or {}
    if action in ("append_section", "update_section", "delete_section"):
        from .worklog import mutate_sections
        return mutate_sections(db, project_id, action, target, payload)
    if action in ("append_backlog", "update_backlog", "delete_backlog"):
        from .worklog import mutate_backlog
        return mutate_backlog(db, project_id, action, target, payload)
    raise InvalidInputError(f"Unknown action: {action}")
```

**Note:** imports are lazy (inside each branch), so Task 3.5 works with `mutate_sections` only; `mutate_backlog` is added in Task 3.6 with no import change needed here.

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/test_worklog.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/karma_flow/worklog.py src/karma_flow/tools.py tests/test_worklog.py
git commit -m "feat: update_worklog section mutations"
```

---

### Task 3.6: `update_worklog` — backlog

**Files:**
- Modify: `src/karma_flow/worklog.py`
- Test: `tests/test_worklog.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow import tools


async def test_append_backlog(db):
    result = await tools.update_worklog(db, "p1", "append_backlog", None,
                                        {"type": "session", "summary": "did a thing",
                                         "tags": ["x"], "details": "details here"})
    assert result["ok"]
    entry = db.backlogs.find_one({"projectId": "p1"})
    assert entry["summary"] == "did a thing"
    assert entry["tags"] == ["x"]


async def test_backlog_entry_ids_increment(db):
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "a"})
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "b"})
    ids = [e["entryId"] for e in db.backlogs.find({"projectId": "p1"}).sort("entryId", 1)]
    assert ids == ["bl-p1-0001", "bl-p1-0002"]


async def test_update_backlog(db):
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "a"})
    first = db.backlogs.find_one({"projectId": "p1"})
    result = await tools.update_worklog(db, "p1", "update_backlog",
                                        {"entryId": first["entryId"]}, {"summary": "renamed"})
    assert result["ok"]
    assert db.backlogs.find_one({"entryId": first["entryId"]})["summary"] == "renamed"


async def test_delete_backlog(db):
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "a"})
    first = db.backlogs.find_one({"projectId": "p1"})
    await tools.update_worklog(db, "p1", "delete_backlog", {"entryId": first["entryId"]}, None)
    assert db.backlogs.count_documents({"projectId": "p1"}) == 0


async def test_delete_missing_backlog_raises_not_found(db):
    try:
        await tools.update_worklog(db, "p1", "delete_backlog", {"entryId": "nope"}, None)
    except Exception as exc:
        assert getattr(exc, "code", None) == "not_found"
        return
    raise AssertionError("expected NotFoundError")
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_worklog.py -v`
Expected: FAIL — `mutate_backlog` missing (`ImportError`).

- [ ] **Step 3: Implement `mutate_backlog` in `worklog.py`**

```python
def _next_entry_id(db: Database, project_id: str) -> str:
    last = db.backlogs.find_one({"projectId": project_id}, sort=[("entryId", -1)])
    n = int(last["entryId"].rsplit("-", 1)[-1]) + 1 if last else 1
    return f"bl-{project_id}-{n:04d}"


def mutate_backlog(db: Database, project_id: str, action: str,
                   target: dict, payload: dict) -> dict:
    if action == "append_backlog":
        from .models import BacklogEntry

        entry = BacklogEntry(
            entryId=_next_entry_id(db, project_id),
            projectId=project_id,
            type=payload["type"],
            summary=payload["summary"],
            details=payload.get("details", ""),
            tags=payload.get("tags", []),
            refs=payload.get("refs", []),
        )
        db.backlogs.insert_one(entry.model_dump())
        return {"ok": True, "entryId": entry.entryId}
    entry_id = target["entryId"]
    if action == "update_backlog":
        update = {k: v for k, v in payload.items() if k not in ("entryId", "projectId")}
        res = db.backlogs.update_one(
            {"projectId": project_id, "entryId": entry_id}, {"$set": update}
        )
        if res.matched_count == 0:
            raise NotFoundError(f"Backlog entry not found: {entry_id}")
        return {"ok": True}
    if action == "delete_backlog":
        res = db.backlogs.delete_one({"projectId": project_id, "entryId": entry_id})
        if res.deleted_count == 0:
            raise NotFoundError(f"Backlog entry not found: {entry_id}")
        return {"ok": True}
    raise InvalidInputError(f"Unknown backlog action: {action}")
```

(Add import `from .errors import NotFoundError`.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_worklog.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/worklog.py tests/test_worklog.py
git commit -m "feat: update_worklog backlog mutations"
```

---

### Task 3.7: `delete_project`

**Files:**
- Modify: `src/karma_flow/tools.py`
- Test: `tests/test_worklog.py` (or a new `tests/test_delete.py`)

- [ ] **Step 1: Write the failing test**

```python
import shutil

from karma_flow import tools
from karma_flow.models import Project, Worklog


async def test_delete_project_removes_all_data(db, tmp_path):
    root = tmp_path / "web-app"
    shutil.copytree(FIXTURES / "web-app", root)
    await tools.sync_project(db, str(root))
    db.worklogs.insert_one(Worklog(projectId="web-app").model_dump())
    result = await tools.delete_project(db, "web-app")
    assert result["ok"]
    assert result["removed"]["projects"] == 1
    assert result["removed"]["worklogs"] == 1
    for coll in ("projects", "worklogs", "assets", "code_index", "backlogs"):
        assert db[coll].count_documents({"projectId": "web-app"}) == 0


async def test_delete_project_unknown_raises_not_found(db):
    try:
        await tools.delete_project(db, "nope")
    except Exception as exc:
        assert getattr(exc, "code", None) == "not_found"
        return
    raise AssertionError("expected NotFoundError")


async def test_delete_project_does_not_touch_source_on_disk(db, tmp_path):
    root = tmp_path / "web-app"
    shutil.copytree(FIXTURES / "web-app", root)
    await tools.sync_project(db, str(root))
    await tools.delete_project(db, "web-app")
    assert (root / "src" / "index.js").exists()


async def test_delete_project_with_assets_on_disk(db, tmp_path):
    root = tmp_path / "web-app"
    shutil.copytree(FIXTURES / "web-app", root)
    (root / "worklog" / "assets").mkdir(parents=True)
    (root / "worklog" / "assets" / "diagram.png").write_bytes(b"x")
    await tools.sync_project(db, str(root))
    assert (root / "worklog" / "assets" / "diagram.png").exists()
    await tools.delete_project(db, "web-app", also_delete_assets_on_disk=True)
    assert not (root / "worklog" / "assets").exists()
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_worklog.py -v`
Expected: FAIL — `tools.delete_project` missing.

- [ ] **Step 3: Implement `delete_project` in `tools.py`**

```python
async def delete_project(
    db: Database, project_id: str, also_delete_assets_on_disk: bool = False
) -> dict:
    project = db.projects.find_one({"projectId": project_id})
    if project is None:
        raise NotFoundError(f"Project not found: {project_id}")
    if also_delete_assets_on_disk:
        import shutil

        from pathlib import Path

        shutil.rmtree(Path(project["rootPath"]) / "worklog" / "assets", ignore_errors=True)
    removed = {
        coll: db[coll].delete_many({"projectId": project_id}).deleted_count
        for coll in ("projects", "worklogs", "backlogs", "assets", "code_index")
    }
    return {"ok": True, "removed": removed}
```

(Add import `from .errors import NotFoundError` — already present from earlier tasks.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_worklog.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/karma_flow/tools.py tests/test_worklog.py
git commit -m "feat: delete_project update tool"
```

## Phase 4 — Search Tool

### Task 4.1: `search`

**Files:**
- Create: `src/karma_flow/search.py`
- Modify: `src/karma_flow/tools.py`
- Test: `tests/test_search.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow import tools
from karma_flow.models import Project, Worklog, WorklogSection


def _seed(db):
    pid = "billing-service"
    db.projects.insert_one(Project(projectId=pid, name="Billing Service",
                                   rootPath="/tmp/billing").model_dump())
    db.worklogs.insert_one(Worklog(projectId=pid, sections=[
        WorklogSection(sectionId="solution", heading="Solution",
                       content="We implemented JWT with refresh token rotation."),
        WorklogSection(sectionId="setup", heading="Setup", content="pip install billing"),
    ]).model_dump())
    db.backlogs.insert_one({"projectId": pid, "entryId": "bl-billing-service-0001",
                            "timestamp": None, "type": "session",
                            "summary": "fixed the refresh token bug", "details": ""})
    db.code_index.insert_one({"projectId": pid, "rootPath": "/tmp/billing",
                              "files": [{"path": "src/auth/jwt.py", "language": "python",
                                         "sizeBytes": 1, "lastModified": None,
                                         "sha256": "a" * 64}],
                              "directories": [], "configFiles": [], "docs": []})
    db.assets.insert_one({"assetId": "as-1", "projectId": pid, "name": "jwt-sequence.png",
                          "relPath": "worklog/assets/jwt-sequence.png", "type": "image",
                          "mime": "image/png", "sizeBytes": 10, "sha256": "a" * 64})


async def test_search_empty_query(db):
    _seed(db)
    assert await tools.search(db, "") == {"results": []}
    assert await tools.search(db, "   !!!   ") == {"results": []}


async def test_search_finds_worklog_section(db):
    _seed(db)
    result = await tools.search(db, "refresh token")
    hits = [r for r in result["results"] if r["index"] == "worklog"]
    assert hits
    assert hits[0]["location"].startswith("sections/")


async def test_search_finds_code_path(db):
    _seed(db)
    result = await tools.search(db, "jwt")
    hits = [r for r in result["results"] if r["index"] == "code"]
    assert hits
    assert "jwt.py" in hits[0]["snippet"]


async def test_search_finds_backlog(db):
    _seed(db)
    result = await tools.search(db, "refresh token bug")
    hits = [r for r in result["results"] if r["index"] == "backlog"]
    assert hits


async def test_search_finds_asset_by_name(db):
    _seed(db)
    result = await tools.search(db, "jwt", scope={"index": "assets"})
    hits = [r for r in result["results"] if r["index"] == "assets"]
    assert hits
    assert hits[0]["snippet"] == "jwt-sequence.png"


async def test_search_scope_by_project(db):
    _seed(db)
    db.projects.insert_one(Project(projectId="other", name="Other", rootPath="/tmp/other").model_dump())
    db.worklogs.insert_one(Worklog(projectId="other", sections=[
        WorklogSection(sectionId="setup", heading="Setup", content="pip install other"),
    ]).model_dump())
    result = await tools.search(db, "pip install", scope={"projectId": "billing-service"})
    assert all(r["projectId"] == "billing-service" for r in result["results"])


async def test_search_scope_by_index(db):
    _seed(db)
    result = await tools.search(db, "jwt", scope={"index": "code"})
    assert result["results"]
    assert all(r["index"] == "code" for r in result["results"])


async def test_search_limit(db):
    _seed(db)
    result = await tools.search(db, "jwt", limit=1)
    assert len(result["results"]) <= 1
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_search.py -v`
Expected: FAIL — `search` module/tool missing.

- [ ] **Step 3: Implement `src/karma_flow/search.py`**

```python
from __future__ import annotations

import re

from pymongo.database import Database

from .index import flatten_sections
from .models import Worklog

TOKEN_RE = re.compile(r"[a-z0-9_]+")


def tokenize(query: str) -> list[str]:
    return TOKEN_RE.findall(query.lower())


def _snippet(text: str, tokens: list[str], width: int = 160) -> str:
    low = text.lower()
    positions = [low.find(t) for t in tokens if t in low]
    pos = min(positions) if positions else 0
    start = max(0, pos - width // 2)
    return text[start : start + width]


def _best_section(wl: Worklog, tokens: list[str]):
    best, best_count, best_loc = None, 0, None
    for path, section in flatten_sections(wl):
        count = sum(1 for t in tokens if t in (section.heading + " " + section.content).lower())
        if count > best_count:
            best, best_count, best_loc = section, count, path
    return best, best_loc


def _project_name(db: Database, project_id: str) -> str:
    p = db.projects.find_one({"projectId": project_id}, {"name": 1})
    return p["name"] if p else project_id


def _code_snippet(doc: dict, tokens: list[str]) -> str:
    for f in doc.get("files", []):
        low = f["path"].lower()
        if any(t in low for t in tokens):
            return f["path"]
    for c in doc.get("configFiles", []):
        if any(t in c.get("content", "").lower() for t in tokens):
            return _snippet(c["content"], tokens)
    for d in doc.get("docs", []):
        if any(t in d.get("excerpt", "").lower() for t in tokens):
            return _snippet(d["excerpt"], tokens)
    return ""


async def search(db: Database, query: str, scope: dict | None = None,
                 limit: int = 20) -> dict:
    tokens = tokenize(query)
    if not tokens:
        return {"results": []}
    scope = scope or {}
    project_filter = scope.get("projectId")
    index = scope.get("index", "all")
    text_query = " ".join(tokens)
    results: list[dict] = []

    def base_filter() -> dict:
        flt: dict = {"$text": {"$search": text_query}}
        if project_filter:
            flt["projectId"] = project_filter
        return flt

    if index in ("all", "worklog"):
        for doc in db.worklogs.find(base_filter(), {"score": {"$meta": "textScore"}}).sort(
            [("score", {"$meta": "textScore"})]
        ):
            wl = Worklog(**doc)
            section, loc = _best_section(wl, tokens)
            if section is None:
                continue
            results.append({
                "projectId": doc["projectId"],
                "projectName": _project_name(db, doc["projectId"]),
                "index": "worklog",
                "location": "sections/" + "/".join(loc),
                "snippet": _snippet(section.content, tokens),
                "score": doc.get("score", 0),
            })
    if index in ("all", "code"):
        for doc in db.code_index.find(base_filter(), {"score": {"$meta": "textScore"}}).sort(
            [("score", {"$meta": "textScore"})]
        ):
            results.append({
                "projectId": doc["projectId"],
                "projectName": _project_name(db, doc["projectId"]),
                "index": "code",
                "location": "code_index",
                "snippet": _code_snippet(doc, tokens),
                "score": doc.get("score", 0),
            })
    if index in ("all", "backlog"):
        for doc in db.backlogs.find(base_filter(), {"score": {"$meta": "textScore"}}).sort(
            [("score", {"$meta": "textScore"})]
        ):
            results.append({
                "projectId": doc["projectId"],
                "projectName": _project_name(db, doc["projectId"]),
                "index": "backlog",
                "location": f"backlogs/{doc['entryId']}",
                "snippet": _snippet(doc.get("summary", "") + " " + doc.get("details", ""), tokens),
                "score": doc.get("score", 0),
            })
    if index in ("all", "assets"):
        for doc in db.assets.find(base_filter(), {"score": {"$meta": "textScore"}}).sort(
            [("score", {"$meta": "textScore"})]
        ):
            results.append({
                "projectId": doc["projectId"],
                "projectName": _project_name(db, doc["projectId"]),
                "index": "assets",
                "location": f"assets/{doc['assetId']}",
                "snippet": doc.get("name", ""),
                "score": doc.get("score", 0),
            })
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"results": results[:limit]}
```

- [ ] **Step 4: Add the `search` tool to `tools.py`**

```python
async def search(db: Database, query: str, scope: dict | None = None,
                 limit: int = 20) -> dict:
    from .search import search as _search

    return await _search(db, query, scope, limit)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/test_search.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/karma_flow/search.py src/karma_flow/tools.py tests/test_search.py
git commit -m "feat: keyword search tool across worklogs, code, and backlog"
```

---

## Phase 5 — Server Assembly, E2E & Hardening

### Task 5.1: FastMCP server + CLI entry point

**Files:**
- Create: `src/karma_flow/server.py`
- Create: `src/karma_flow/cli.py`
- Test: `tests/test_server.py`

- [ ] **Step 1: Write the failing test**

```python
from karma_flow.server import create_server


def test_server_registers_seven_tools(db):
    mcp = create_server(db)
    tool_manager = mcp._tool_manager
    names = {t.name for t in tool_manager.list_tools()}
    assert names == {
        "list_projects", "read_project_index", "read_worklog",
        "sync_project", "update_worklog", "delete_project", "search",
    }
```

**Note:** If `_tool_manager` does not exist in the installed `mcp` version, adapt using the SDK's test utilities (e.g. `mcp.shared.memory.create_connected_server_and_client_session` + `ClientSession.list_tools()`).

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_server.py -v`
Expected: FAIL — `server` module missing.

- [ ] **Step 3: Implement `src/karma_flow/server.py`**

```python
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pymongo.database import Database

from . import tools

SERVER_NAME = "karma-flow"


def create_server(db: Database) -> FastMCP:
    mcp = FastMCP(SERVER_NAME)

    @mcp.tool()
    async def list_projects(status: str | None = None,
                            project_type: str | None = None) -> dict:
        return await tools.list_projects(db, status, project_type)

    @mcp.tool()
    async def read_project_index(project_id: str) -> dict:
        return await tools.read_project_index(db, project_id)

    @mcp.tool()
    async def read_worklog(project_id: str, section_id: str | None = None,
                           subsection_path: str | None = None) -> dict:
        return await tools.read_worklog(db, project_id, section_id, subsection_path)

    @mcp.tool()
    async def sync_project(path: str, project_id: str | None = None,
                           project_name: str | None = None,
                           project_type: str | None = None) -> dict:
        return await tools.sync_project(db, path, project_id, project_name, project_type)

    @mcp.tool()
    async def update_worklog(project_id: str, action: str, target: dict | None = None,
                             payload: dict | None = None) -> dict:
        return await tools.update_worklog(db, project_id, action, target, payload)

    @mcp.tool()
    async def delete_project(project_id: str,
                             also_delete_assets_on_disk: bool = False) -> dict:
        return await tools.delete_project(db, project_id, also_delete_assets_on_disk)

    @mcp.tool()
    async def search(query: str, scope: dict | None = None, limit: int = 20) -> dict:
        return await tools.search(db, query, scope, limit)

    return mcp
```

- [ ] **Step 4: Implement `src/karma_flow/cli.py`**

```python
from __future__ import annotations

import argparse

from .config import Config
from .db import bootstrap, connect
from .server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Karma Flow MCP server")
    parser.add_argument("--mongodb-uri", default=None,
                        help="MongoDB URI (default: $KARMA_FLOW_MONGODB_URI or mongodb://localhost:27017/karma-flow)")
    args = parser.parse_args()
    config = Config(args.mongodb_uri)
    client = connect(config)
    db = client[config.database_name]
    bootstrap(db)
    server = create_server(db)
    server.run()


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/test_server.py -v`
Expected: PASS.

- [ ] **Step 6: Manual smoke (do not automate — blocks on stdio)**

Run: `KARMA_FLOW_MONGODB_URI=mongodb://localhost:27017/karma-flow python -m karma_flow.cli --help`
Expected: prints the `--mongodb-uri` help and exits 0.

- [ ] **Step 7: Commit**

```bash
git add src/karma_flow/server.py src/karma_flow/cli.py tests/test_server.py
git commit -m "feat: fastmcp server registration and cli entry point"
```

---

### Task 5.2: End-to-end integration tests

**Files:**
- Create: `tests/test_e2e.py`

- [ ] **Step 1: Write the failing test** (the E2E flow: sync → read → search → worklog → backlog → delete, for every fixture project type)

```python
import shutil
from pathlib import Path

import pytest

from karma_flow import tools

FIXTURES = Path(__file__).parent / "fixtures"

KEYWORDS = {"web-app": "widget", "cli-tool": "beep", "data-science": "latent"}


@pytest.mark.parametrize("fixture,keyword", list(KEYWORDS.items()))
async def test_full_project_round_trip(db, tmp_path, fixture, keyword):
    root = tmp_path / fixture
    shutil.copytree(FIXTURES / fixture, root)
    sync = await tools.sync_project(db, str(root))
    project_id = sync["projectId"]
    assert sync["projectType"]

    listed = await tools.list_projects(db)
    assert any(p["projectId"] == project_id for p in listed["projects"])

    await tools.update_worklog(db, project_id, "append_section", None, {
        "sectionId": "problem-statement",
        "heading": "Problem Statement",
        "content": f"This project deals with {keyword} widgets and uses precise language.",
    })

    found = await tools.search(db, keyword, scope={"projectId": project_id})
    assert found["results"]

    idx = await tools.read_project_index(db, project_id)
    assert idx["worklog"]["sectionTree"]
    assert idx["code"]["fileCount"] > 0

    wl = await tools.read_worklog(db, project_id, section_id="problem-statement")
    assert keyword in wl["content"]

    await tools.update_worklog(db, project_id, "append_backlog", None, {
        "type": "session", "summary": f"worked on {fixture}",
    })
    idx2 = await tools.read_project_index(db, project_id)
    assert idx2["backlog"]["entryCount"] == 1

    deleted = await tools.delete_project(db, project_id)
    assert deleted["removed"]["projects"] == 1
```

- [ ] **Step 2: Run the E2E suite** (this task's code is already implemented by earlier tasks — run it to confirm everything holds together; if any earlier task's code breaks this flow, fix it here with the systematic-debugging skill, do not paper over it)

Run: `python -m pytest tests/test_e2e.py -v`
Expected: PASS.

- [ ] **Step 3: Run the full suite + lint**

```bash
python -m pytest -q
python -m ruff check src tests
```

- [ ] **Step 4: Commit**

```bash
git add tests/test_e2e.py
git commit -m "test: end-to-end round trip across all project types"
```

---

### Task 5.3: Harden edge cases + final pass

**Files:**
- Modify: `src/karma_flow/sync.py`, `src/karma_flow/tools.py` (only if tests reveal gaps)
- Test: `tests/test_sync.py`, `tests/test_search.py`

- [ ] **Step 1: Write failing tests for edge cases**

```python
def test_scan_tree_respects_max_files(tmp_path):
    from karma_flow.sync import MAX_FILES, scan_tree

    # create MAX_FILES + 10 tiny files
    for i in range(MAX_FILES + 10):
        (tmp_path / f"f{i:05d}.txt").write_text("x")
    idx = scan_tree(tmp_path)
    assert len(idx.files) == MAX_FILES


async def test_search_case_insensitive(db):
    from karma_flow.models import Project, Worklog, WorklogSection

    pid = "p1"
    db.projects.insert_one(Project(projectId=pid, name="P1", rootPath="/tmp/p1").model_dump())
    db.worklogs.insert_one(Worklog(projectId=pid, sections=[
        WorklogSection(sectionId="setup", heading="Setup", content="Install the Widget SDK now."),
    ]).model_dump())
    result = await tools.search(db, "widget sdk")
    assert result["results"]


async def test_sync_project_empty_dir_produces_code_index(db, tmp_path):
    result = await tools.sync_project(db, str(tmp_path))
    assert result["filesScanned"] == 0
    assert db.code_index.count_documents({"projectId": result["projectId"]}) == 1
```

- [ ] **Step 2: Run to verify they fail**

Run: `python -m pytest tests/test_sync.py tests/test_search.py -v`
Expected: the max-files and case-insensitivity tests may reveal real bugs (e.g. `$text` stemming) — fix implementation accordingly. The empty-dir test should already pass.

- [ ] **Step 3: Fix implementation until the whole suite passes**

```bash
python -m pytest -q
python -m ruff check src tests
```

- [ ] **Step 4: Commit**

```bash
git add src tests
git commit -m "test: harden edge cases for max files, empty repos, and search case-insensitivity"
```

---

## Verification summary (definition of done)

When the plan is fully executed:

- `python -m pytest -q` → all green against a real in-memory mongod.
- `python -m ruff check src tests` → clean.
- 7 MCP tools registered: `list_projects`, `read_project_index`, `read_worklog`, `sync_project`, `update_worklog`, `delete_project`, `search`.
- End-to-end round trip passes for `web-app`, `cli-tool`, and `data-science` fixture repos.
- Every task above ends with a commit; history is linear and each commit is independently green.

## Post-implementation follow-ups (not part of this plan)

- Validate the 9-section work log against 2–3 real projects of different types; adjust SOP in `docs/SPECIFICATION.md` if needed.
- Benchmark search latency on 50+ projects; decide whether the custom inverted index (spec §10.4) is warranted.
- Wire up the server in an agent (e.g. opencode) and run a live "how did I implement X?" session.



