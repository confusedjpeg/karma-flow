from karma_flow import tools
from karma_flow.models import Asset, CodeIndex, Project, Worklog, WorklogSection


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


def _seed_wl(db, pid="billing-service"):
    db.worklogs.insert_one(Worklog(projectId=pid, sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="uses jwt",
                       subSections=[
                           WorklogSection(sectionId="implementation", heading="Impl",
                                          content="jwt rotation")]),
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
