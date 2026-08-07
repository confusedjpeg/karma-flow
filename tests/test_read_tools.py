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
