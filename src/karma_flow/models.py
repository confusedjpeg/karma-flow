from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

MAX_SECTION_DEPTH = 5


def utcnow() -> datetime:
    return datetime.now(UTC)


class WorklogSection(BaseModel):
    sectionId: str
    heading: str
    contentType: Literal["markdown", "html", "text"] = "markdown"
    content: str = ""
    order: int = 0
    subSections: list[WorklogSection] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_depth(self) -> WorklogSection:
        self._validate_depth(1)
        return self

    def _validate_depth(self, depth: int) -> None:
        if depth > MAX_SECTION_DEPTH:
            raise ValueError(f"WorklogSection nesting exceeds max depth {MAX_SECTION_DEPTH}")
        for sub in self.subSections:
            sub._validate_depth(depth + 1)


class Worklog(BaseModel):
    projectId: str
    title: str = "work_log.html"
    sourceFormat: Literal["html", "markdown"] = "html"
    updatedAt: datetime = Field(default_factory=utcnow)
    sections: list[WorklogSection] = Field(default_factory=list)


class BacklogEntry(BaseModel):
    entryId: str
    projectId: str
    timestamp: datetime = Field(default_factory=utcnow)
    type: Literal["session", "task", "note", "decision"]
    summary: str
    details: str = ""
    tags: list[str] = Field(default_factory=list)
    refs: list[dict] = Field(default_factory=list)


class Asset(BaseModel):
    assetId: str
    projectId: str
    name: str
    relPath: str
    type: Literal["image", "pdf", "diagram", "other"]
    mime: str
    sizeBytes: int
    sha256: str
    importedAt: datetime = Field(default_factory=utcnow)


class CodeFile(BaseModel):
    path: str
    language: str | None
    sizeBytes: int
    lastModified: datetime
    sha256: str


class CodeIndex(BaseModel):
    projectId: str
    rootPath: str
    builtAt: datetime = Field(default_factory=utcnow)
    files: list[CodeFile] = Field(default_factory=list)
    directories: list[dict] = Field(default_factory=list)
    configFiles: list[dict] = Field(default_factory=list)
    docs: list[dict] = Field(default_factory=list)


class Project(BaseModel):
    projectId: str
    name: str
    rootPath: str
    projectType: str | None = None
    techStack: list[str] = Field(default_factory=list)
    description: str = ""
    status: Literal["active", "archived"] = "active"
    createdAt: datetime = Field(default_factory=utcnow)
    lastSyncedAt: datetime = Field(default_factory=utcnow)
    stats: dict = Field(default_factory=dict)
    version: int = 1
