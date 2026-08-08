from __future__ import annotations

import os
from urllib.parse import urlparse, urlunparse

from pymongo.uri_parser import parse_uri

DEFAULT_MONGODB_URI = "mongodb://localhost:27017/karma-flow"
DEFAULT_DATABASE = "karma-flow"
ENV_MONGODB_URI = "KARMA_FLOW_MONGODB_URI"
SUPPORTED_SCHEMES = {"mongodb", "mongodb+srv"}


def _redact_uri(uri: str) -> str:
    parsed = urlparse(uri)
    if "@" not in parsed.netloc:
        return uri
    _, _, host = parsed.netloc.rpartition("@")
    redacted_netloc = f"{host}" if not parsed.username else f"user:*****@{host}"
    return urlunparse(parsed._replace(netloc=redacted_netloc))


class Config:
    def __init__(self, mongodb_uri: str | None = None) -> None:
        raw = mongodb_uri or os.environ.get(ENV_MONGODB_URI) or DEFAULT_MONGODB_URI
        self.mongodb_uri = self._validate(raw)
        self.database_name = self._db_name(self.mongodb_uri)

    @staticmethod
    def _validate(uri: str) -> str:
        parsed = urlparse(uri)
        if parsed.scheme not in SUPPORTED_SCHEMES or not parsed.hostname:
            raise ValueError(f"Invalid MongoDB URI scheme/host: {_redact_uri(uri)!r}")
        try:
            if parsed.scheme == "mongodb+srv":
                # pymongo's parse_uri performs a blocking DNS SRV lookup for
                # mongodb+srv URIs regardless of the validate flag, so validate
                # those offline instead of doing network I/O at construction.
                if parsed.port is not None:
                    raise ValueError("Port is not allowed with mongodb+srv")
            else:
                parse_uri(uri, validate=False)
        except Exception as exc:
            raise ValueError(f"Invalid MongoDB URI: {_redact_uri(uri)!r}: {exc}") from exc
        return uri

    @staticmethod
    def _db_name(uri: str) -> str:
        path = urlparse(uri).path.lstrip("/")
        db = path.split("/")[0].split("?")[0]
        return db or DEFAULT_DATABASE
