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
    db.projects.insert_one(
        Project(projectId="other", name="Other", rootPath="/tmp/other").model_dump())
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


async def test_search_case_insensitive(db):
    pid = "p1"
    db.projects.insert_one(Project(projectId=pid, name="P1", rootPath="/tmp/p1").model_dump())
    db.worklogs.insert_one(Worklog(projectId=pid, sections=[
        WorklogSection(sectionId="setup", heading="Setup", content="Install the Widget SDK now."),
    ]).model_dump())
    result = await tools.search(db, "widget sdk")
    assert result["results"]
