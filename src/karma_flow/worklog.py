from __future__ import annotations

from pydantic import ValidationError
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
    elif action in ("update_section", "delete_section"):
        try:
            section_id = target["sectionId"]
        except KeyError as exc:
            raise InvalidInputError("Missing target.sectionId") from exc
        ids = [section_id]
        if target.get("subsectionPath"):
            ids += [p for p in target["subsectionPath"].split("/") if p]
        if action == "update_section":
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
        else:
            remove_section(wl, ids)
    else:
        raise InvalidInputError(f"Unknown section action: {action}")
    save_worklog(db, wl)
    return {"ok": True, "updatedAt": wl.updatedAt.isoformat()}


def _next_entry_id(db: Database, project_id: str) -> str:
    last = db.backlogs.find_one({"projectId": project_id}, sort=[("entryId", -1)])
    n = 1
    if last:
        try:
            n = int(last["entryId"].rsplit("-", 1)[-1]) + 1
        except ValueError:
            n = 1
    return f"bl-{project_id}-{n:04d}"


def mutate_backlog(db: Database, project_id: str, action: str,
                   target: dict, payload: dict) -> dict:
    if action == "append_backlog":
        from .models import BacklogEntry

        try:
            entry = BacklogEntry(
                entryId=_next_entry_id(db, project_id),
                projectId=project_id,
                type=payload["type"],
                summary=payload["summary"],
                details=payload.get("details", ""),
                tags=payload.get("tags", []),
                refs=payload.get("refs", []),
            )
        except (ValidationError, KeyError) as exc:
            raise InvalidInputError(f"Invalid backlog payload: {exc}") from exc
        db.backlogs.insert_one(entry.model_dump())
        return {"ok": True, "entryId": entry.entryId}
    try:
        entry_id = target["entryId"]
    except KeyError as exc:
        raise InvalidInputError("Missing entryId in target") from exc
    if action == "update_backlog":
        from .models import BacklogEntry

        existing = db.backlogs.find_one({"projectId": project_id, "entryId": entry_id})
        if existing is None:
            raise NotFoundError(f"Backlog entry not found: {entry_id}")
        merged = {**existing, **payload}
        merged.pop("_id", None)
        merged["projectId"] = project_id
        merged["entryId"] = entry_id
        try:
            validated = BacklogEntry.model_validate(merged)
        except ValidationError as exc:
            raise InvalidInputError(f"Invalid backlog update: {exc}") from exc
        update = validated.model_dump()
        update.pop("entryId", None)
        update.pop("projectId", None)
        db.backlogs.update_one(
            {"projectId": project_id, "entryId": entry_id}, {"$set": update}
        )
        return {"ok": True}
    if action == "delete_backlog":
        res = db.backlogs.delete_one({"projectId": project_id, "entryId": entry_id})
        if res.deleted_count == 0:
            raise NotFoundError(f"Backlog entry not found: {entry_id}")
        return {"ok": True}
    raise InvalidInputError(f"Unknown backlog action: {action}")
