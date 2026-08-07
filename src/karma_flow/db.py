from __future__ import annotations

from urllib.parse import urlparse, urlunparse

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


def _redact_uri(uri: str) -> str:
    parsed = urlparse(uri)
    if "@" not in parsed.netloc:
        return uri
    _, _, host = parsed.netloc.rpartition("@")
    redacted_netloc = f"{host}" if not parsed.username else f"user:*****@{host}"
    return urlunparse(parsed._replace(netloc=redacted_netloc))


def connect(config: Config) -> MongoClient:
    client = None
    try:
        client = MongoClient(config.mongodb_uri, serverSelectionTimeoutMS=3000)
        client.admin.command("ping")
        return client
    except PyMongoError as exc:
        if client is not None:
            client.close()
        raise ConnectionError(
            f"Cannot connect to MongoDB at {_redact_uri(config.mongodb_uri)}: {exc}"
        ) from exc


def ensure_indexes(db) -> None:
    db.projects.create_index([("projectId", 1)], unique=True)
    db.worklogs.create_index([("projectId", 1)], unique=True)
    db.backlogs.create_index([("projectId", 1), ("timestamp", -1)])
    db.assets.create_index([("projectId", 1)])
    db.code_index.create_index([("projectId", 1)], unique=True)
    for coll, fields in TEXT_INDEXES.items():
        kwargs = {"name": "text_index"}
        if coll == "code_index":
            kwargs["language_override"] = "textLang"
        db[coll].create_index(fields, **kwargs)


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
