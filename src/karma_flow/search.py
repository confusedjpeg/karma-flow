from __future__ import annotations

import re

from pymongo.database import Database

from .errors import InvalidInputError
from .index import flatten_sections
from .models import Worklog

TOKEN_RE = re.compile(r"[a-z0-9_]+")
VALID_INDEXES = {"all", "worklog", "code", "backlog", "assets"}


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
    if index not in VALID_INDEXES:
        raise InvalidInputError(f"Unknown search index: {index}")
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        raise InvalidInputError(f"limit must be a positive integer, got {limit!r}") from None
    limit = max(1, min(limit, 200))
    text_query = " ".join(tokens)
    groups: list[list[dict]] = []

    def base_filter() -> dict:
        flt: dict = {"$text": {"$search": text_query}}
        if project_filter:
            flt["projectId"] = project_filter
        return flt

    if index in ("all", "worklog"):
        hits = []
        for doc in db.worklogs.find(base_filter(), {"score": {"$meta": "textScore"}}).sort(
            [("score", {"$meta": "textScore"})]
        ):
            wl = Worklog(**doc)
            section, loc = _best_section(wl, tokens)
            if section is None:
                continue
            hits.append({
                "projectId": doc["projectId"],
                "projectName": _project_name(db, doc["projectId"]),
                "index": "worklog",
                "location": "sections/" + "/".join(loc),
                "snippet": _snippet(section.content, tokens),
                "score": doc.get("score", 0),
            })
        groups.append(hits)
    if index in ("all", "code"):
        hits = []
        for doc in db.code_index.find(base_filter(), {"score": {"$meta": "textScore"}}).sort(
            [("score", {"$meta": "textScore"})]
        ):
            hits.append({
                "projectId": doc["projectId"],
                "projectName": _project_name(db, doc["projectId"]),
                "index": "code",
                "location": "code_index",
                "snippet": _code_snippet(doc, tokens),
                "score": doc.get("score", 0),
            })
        groups.append(hits)
    if index in ("all", "backlog"):
        hits = []
        for doc in db.backlogs.find(base_filter(), {"score": {"$meta": "textScore"}}).sort(
            [("score", {"$meta": "textScore"})]
        ):
            hits.append({
                "projectId": doc["projectId"],
                "projectName": _project_name(db, doc["projectId"]),
                "index": "backlog",
                "location": f"backlogs/{doc['entryId']}",
                "snippet": _snippet(doc.get("summary", "") + " " + doc.get("details", ""), tokens),
                "score": doc.get("score", 0),
            })
        groups.append(hits)
    if index in ("all", "assets"):
        hits = []
        for doc in db.assets.find(base_filter(), {"score": {"$meta": "textScore"}}).sort(
            [("score", {"$meta": "textScore"})]
        ):
            hits.append({
                "projectId": doc["projectId"],
                "projectName": _project_name(db, doc["projectId"]),
                "index": "assets",
                "location": f"assets/{doc['assetId']}",
                "snippet": doc.get("name", ""),
                "score": doc.get("score", 0),
            })
        groups.append(hits)

    results: list[dict] = []
    for hits in groups:
        if not hits:
            continue
        best = hits[0]["score"]
        for hit in hits[:limit]:
            hit["score"] = hit["score"] / best if best else 0.0
            results.append(hit)
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"results": results[:limit]}
