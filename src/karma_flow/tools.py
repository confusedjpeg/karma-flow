from __future__ import annotations

from pathlib import Path

from pymongo.database import Database
from slugify import slugify

from .errors import InvalidInputError, NotFoundError
from .index import find_section, section_dict
from .models import Project, Worklog, utcnow
from .sync import detect_project_type, scan_tree, sync_assets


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


async def delete_project(
    db: Database, project_id: str, also_delete_assets_on_disk: bool = False
) -> dict:
    project = db.projects.find_one({"projectId": project_id})
    if project is None:
        raise NotFoundError(f"Project not found: {project_id}")
    if also_delete_assets_on_disk:
        import shutil

        shutil.rmtree(Path(project["rootPath"]) / "worklog" / "assets", ignore_errors=True)
    removed = {
        coll: db[coll].delete_many({"projectId": project_id}).deleted_count
        for coll in ("projects", "worklogs", "backlogs", "assets", "code_index")
    }
    return {"ok": True, "removed": removed}


async def update_worklog(
    db: Database, project_id: str, action: str,
    target: dict | None = None, payload: dict | None = None,
) -> dict:
    target = target or {}
    payload = payload or {}
    if db.projects.find_one({"projectId": project_id}) is None:
        raise NotFoundError(f"Project not found: {project_id}")
    if action in ("append_section", "update_section", "delete_section"):
        from .worklog import mutate_sections
        return mutate_sections(db, project_id, action, target, payload)
    if action in ("append_backlog", "update_backlog", "delete_backlog"):
        from .worklog import mutate_backlog
        return mutate_backlog(db, project_id, action, target, payload)
    raise InvalidInputError(f"Unknown action: {action}")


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
    base = project_id or slugify(root.name) or "project"
    slug = base
    n = 2
    existing = db.projects.find_one({"projectId": slug})
    while existing and Path(existing["rootPath"]).resolve() != root:
        slug = f"{base}-{n}"
        n += 1
        existing = db.projects.find_one({"projectId": slug})
    code_index = scan_tree(root)
    ptype = project_type or detect_project_type(code_index.files, code_index.configFiles)
    description = ""
    for d in code_index.docs:
        if "README" in d["path"].upper():
            description = d["excerpt"].strip().split("\n")[0]
            break
    tech_stack = sorted({f["language"] for f in code_index.files if f["language"]})
    code_doc = code_index.model_dump()
    code_doc["projectId"] = slug
    db.code_index.replace_one({"projectId": slug}, code_doc, upsert=True)
    assets = sync_assets(db, slug, root)
    stats = {
        "fileCount": len(code_index.files),
        "assetCount": len(assets),
        "worklogSectionCount": db.worklogs.count_documents({"projectId": slug}),
    }
    now = utcnow()
    if existing is None:
        project = Project(
            projectId=slug,
            name=project_name or root.name,
            rootPath=str(root),
            projectType=ptype,
            techStack=tech_stack,
            description=description,
            version=1,
            stats=stats,
            lastSyncedAt=now,
        )
        db.projects.insert_one(project.model_dump())
        action = "created"
    else:
        db.projects.update_one(
            {"projectId": slug},
            {
                "$set": {
                    "name": project_name or existing["name"],
                    "rootPath": str(root),
                    "projectType": ptype,
                    "techStack": tech_stack,
                    "description": description or existing.get("description", ""),
                    "lastSyncedAt": now,
                    "stats": stats,
                },
                "$inc": {"version": 1},
            },
        )
        action = "updated"
    return {
        "projectId": slug,
        "action": action,
        "filesScanned": len(code_index.files),
        "assetCount": len(assets),
        "projectType": ptype,
        "truncated": code_index.truncated,
    }


async def search(db: Database, query: str, scope: dict | None = None,
                 limit: int = 20) -> dict:
    from .search import search as _search

    return await _search(db, query, scope, limit)
