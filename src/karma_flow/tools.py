from __future__ import annotations

from pymongo.database import Database

from .errors import NotFoundError
from .models import Worklog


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
