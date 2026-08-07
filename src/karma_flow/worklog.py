from __future__ import annotations

from pydantic import ValidationError
from pymongo.database import Database

from .errors import InvalidInputError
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
        if any(s.sectionId == payload["sectionId"] for s in wl.sections):
            raise InvalidInputError(f"Section already exists: {payload['sectionId']}")
        try:
            section = WorklogSection(
                sectionId=payload["sectionId"],
                heading=payload.get("heading", payload["sectionId"]),
                contentType=payload.get("contentType", "markdown"),
                content=payload.get("content", ""),
            )
        except (ValidationError, KeyError) as exc:
            raise InvalidInputError(f"Invalid section payload: {exc}") from exc
        wl.sections.append(section)
    elif action == "update_section":
        ids = [target["sectionId"]]
        if target.get("subsectionPath"):
            ids += [p for p in target["subsectionPath"].split("/") if p]
        section = find_section(wl, ids)
        try:
            if "heading" in payload:
                section.heading = payload["heading"]
            if "content" in payload:
                section.content = payload["content"]
            if "contentType" in payload:
                section.contentType = payload["contentType"]
        except ValidationError as exc:
            raise InvalidInputError(f"Invalid section update: {exc}") from exc
    elif action == "delete_section":
        ids = [target["sectionId"]]
        if target.get("subsectionPath"):
            ids += [p for p in target["subsectionPath"].split("/") if p]
        remove_section(wl, ids)
    else:
        raise InvalidInputError(f"Unknown section action: {action}")
    save_worklog(db, wl)
    return {"ok": True, "updatedAt": wl.updatedAt.isoformat()}
