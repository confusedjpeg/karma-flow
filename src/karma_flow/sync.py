from __future__ import annotations

import hashlib
import mimetypes
import os
from datetime import UTC, datetime
from pathlib import Path

from .errors import InvalidInputError
from .models import CodeIndex, utcnow

EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "build", "dist", "out", "venv",
    ".venv", ".env", ".next", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".idea", ".vscode", ".tox", ".cache", "target", ".ipynb_checkpoints",
}
MAX_FILES = 20_000
MAX_READ_BYTES = 256 * 1024

LANG_BY_EXT = {
    ".py": "python", ".js": "javascript", ".ts": "typescript", ".tsx": "typescript",
    ".jsx": "javascript", ".go": "go", ".rs": "rust", ".java": "java",
    ".c": "c", ".h": "c", ".cpp": "cpp", ".hpp": "cpp", ".cs": "csharp",
    ".rb": "ruby", ".php": "php", ".swift": "swift", ".kt": "kotlin",
    ".sql": "sql", ".html": "html", ".css": "css", ".scss": "scss",
    ".json": "json", ".yaml": "yaml", ".yml": "yaml", ".toml": "toml",
    ".md": "markdown", ".ipynb": "jupyter", ".sh": "shell", ".zsh": "shell",
    ".bash": "shell", ".vue": "vue", ".svelte": "svelte", ".dart": "dart",
    ".ex": "elixir",
}

CONFIG_FILES = {
    "package.json", "pyproject.toml", "Cargo.toml", "go.mod", "requirements.txt",
    "Pipfile", "pom.xml", "build.gradle", "composer.json", "Gemfile",
    "Dockerfile", "docker-compose.yml", "Makefile", "tsconfig.json",
    ".env.example", "setup.cfg", "manage.py", "vite.config.js", "vite.config.ts",
    "next.config.js", "next.config.ts",
}

DOC_FILES = {
    "README.md", "README.rst", "README", "readme.md", "readme.rst",
    "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE", "LICENSE.md",
}
DOC_DIRS = {"docs", "doc"}

ASSET_DIR = "worklog/assets"
ASSET_TYPE_BY_EXT = {
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image",
    ".svg": "image", ".webp": "image", ".pdf": "pdf",
}


def sync_assets(db, project_id: str, root: Path) -> list[dict]:
    asset_root = root / ASSET_DIR
    existing = {
        a["sha256"] for a in db.assets.find({"projectId": project_id}, {"sha256": 1})
    }
    seen: set[str] = set()
    upserted: list[dict] = []
    if asset_root.is_dir():
        for path in asset_root.rglob("*"):
            try:
                if not path.is_file():
                    continue
                rel = path.relative_to(root).as_posix()
                digest = _sha256(path)
                size_bytes = path.stat().st_size
                mime, _ = mimetypes.guess_type(path.name)
            except OSError:
                continue
            seen.add(digest)
            asset = {
                "assetId": f"{project_id}-{digest[:8]}",
                "projectId": project_id,
                "name": path.name,
                "relPath": rel,
                "type": ASSET_TYPE_BY_EXT.get(path.suffix.lower(), "other"),
                "mime": mime or "application/octet-stream",
                "sizeBytes": size_bytes,
                "sha256": digest,
            }
            db.assets.update_one(
                {"projectId": project_id, "sha256": digest},
                {"$set": asset, "$setOnInsert": {"importedAt": utcnow()}},
                upsert=True,
            )
            upserted.append(asset)
    stale = existing - seen
    if stale:
        db.assets.delete_many({"projectId": project_id, "sha256": {"$in": list(stale)}})
    return upserted


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_small(path: Path) -> str:
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_READ_BYTES + 1)
    except OSError:
        return ""
    return data[:MAX_READ_BYTES].decode("utf-8", errors="replace")


def detect_project_type(files: list[dict], config_files: list[dict]) -> str | None:
    names = {c["path"].split("/")[-1] for c in config_files}
    names |= {f["path"].split("/")[-1] for f in files}
    if "package.json" in names or any(
        n in names for n in ("next.config.js", "next.config.ts", "vite.config.js", "vite.config.ts")
    ):
        return "web-app"
    has_py = any(n in names for n in ("pyproject.toml", "requirements.txt", "Pipfile", "setup.py"))
    has_nb = any(f["path"].endswith(".ipynb") for f in files)
    if has_py:
        return "data-science" if has_nb else "cli"
    if any(n in names for n in ("Cargo.toml", "go.mod", "Makefile")):
        return "cli"
    return None


def scan_tree(root: Path) -> CodeIndex:
    root = root.resolve()
    if not root.is_dir():
        raise InvalidInputError(f"Path is not a directory: {root}")
    files: list[dict] = []
    directories: list[dict] = []
    config_files: list[dict] = []
    docs: list[dict] = []
    seen = 0
    truncated = False
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        rel_dir = Path(dirpath).relative_to(root)
        for d in dirnames:
            directories.append({"path": (rel_dir / d).as_posix(), "depth": len(rel_dir.parts) + 1})
        for name in sorted(filenames):
            if seen >= MAX_FILES:
                truncated = True
                dirnames[:] = []
                break
            full = Path(dirpath, name)
            rel = full.relative_to(root).as_posix()
            if name.startswith(".env") and name not in CONFIG_FILES:
                continue
            if name in CONFIG_FILES:
                config_files.append({"path": rel, "content": _read_small(full)})
                continue
            rel_parent_parts = rel_dir.parts
            is_doc = name in DOC_FILES or (
                any(part in DOC_DIRS for part in rel_parent_parts)
                and full.suffix.lower() in {".md", ".rst", ".txt"}
            )
            if is_doc:
                docs.append({"path": rel, "excerpt": _read_small(full)[:2000]})
                continue
            try:
                stat = full.stat()
            except OSError:
                continue
            lang = LANG_BY_EXT.get(full.suffix.lower())
            if lang is None and stat.st_size > MAX_READ_BYTES:
                continue
            try:
                sha = _sha256(full)
            except OSError:
                continue
            files.append({
                "path": rel,
                "language": lang,
                "sizeBytes": stat.st_size,
                "lastModified": datetime.fromtimestamp(stat.st_mtime, tz=UTC),
                "sha256": sha,
            })
            seen += 1
        if truncated:
            break
    return CodeIndex(
        projectId="placeholder",
        rootPath=str(root),
        files=files,
        directories=directories,
        configFiles=config_files,
        docs=docs,
        truncated=truncated,
    )
