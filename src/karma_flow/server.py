from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pymongo.database import Database

from . import tools

SERVER_NAME = "karma-flow"


def create_server(db: Database) -> FastMCP:
    mcp = FastMCP(SERVER_NAME)

    @mcp.tool(description=(
        "List all synced projects (Layer-1 index). Optional filters: status (active|archived), "
        "project_type."
    ))
    async def list_projects(status: str | None = None,
                            project_type: str | None = None) -> dict:
        return await tools.list_projects(db, status, project_type)

    @mcp.tool(description=(
        "Return a project's sub-indexes: worklog section tree, backlog count, assets, and code "
        "summary. Args are snake_case: project_id."
    ))
    async def read_project_index(project_id: str) -> dict:
        return await tools.read_project_index(db, project_id)

    @mcp.tool(description=(
        "Read a work log or one section. Pass project_id; optionally section_id and "
        "subsection_path ('a/b') to read a specific section. Returns the full log when "
        "section_id is omitted."
    ))
    async def read_worklog(project_id: str, section_id: str | None = None,
                           subsection_path: str | None = None) -> dict:
        return await tools.read_worklog(db, project_id, section_id, subsection_path)

    @mcp.tool(description=(
        "Scan a codebase on the LOCAL filesystem path and index it. path is a server-local "
        "directory. Optional: project_id (slug), project_name, project_type override."
    ))
    async def sync_project(path: str, project_id: str | None = None,
                           project_name: str | None = None,
                           project_type: str | None = None) -> dict:
        return await tools.sync_project(db, path, project_id, project_name, project_type)

    @mcp.tool(description=(
        "Mutate a project's work log. action in (append_section, update_section, "
        "delete_section, append_backlog, update_backlog, delete_backlog). target/payload are "
        "dicts with camelCase keys (sectionId, subsectionPath, entryId, type, summary, details, "
        "tags, refs)."
    ))
    async def update_worklog(project_id: str, action: str, target: dict | None = None,
                             payload: dict | None = None) -> dict:
        return await tools.update_worklog(db, project_id, action, target, payload)

    @mcp.tool(description=(
        "Delete a project and all its indexed data from the database. WARNING: "
        "also_delete_assets_on_disk=True removes the on-disk worklog/assets directory (never "
        "the source code)."
    ))
    async def delete_project(project_id: str,
                             also_delete_assets_on_disk: bool = False) -> dict:
        return await tools.delete_project(db, project_id, also_delete_assets_on_disk)

    @mcp.tool(description=(
        "Keyword search across all projects' work logs, code indexes, backlogs, and assets. "
        "scope={'projectId': ..., 'index': 'all|worklog|code|backlog|assets'}, limit caps "
        "results."
    ))
    async def search(query: str, scope: dict | None = None, limit: int = 20) -> dict:
        return await tools.search(db, query, scope, limit)

    return mcp
