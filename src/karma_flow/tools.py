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
