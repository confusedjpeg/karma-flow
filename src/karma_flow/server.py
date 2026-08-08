from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pymongo.database import Database

from . import tools

SERVER_NAME = "karma-flow"


def create_server(db: Database) -> FastMCP:
    mcp = FastMCP(SERVER_NAME)

    @mcp.tool()
    async def list_projects(status: str | None = None,
                            project_type: str | None = None) -> dict:
        return await tools.list_projects(db, status, project_type)

    @mcp.tool()
    async def read_project_index(project_id: str) -> dict:
        return await tools.read_project_index(db, project_id)

    @mcp.tool()
    async def read_worklog(project_id: str, section_id: str | None = None,
                           subsection_path: str | None = None) -> dict:
        return await tools.read_worklog(db, project_id, section_id, subsection_path)

    @mcp.tool()
    async def sync_project(path: str, project_id: str | None = None,
                           project_name: str | None = None,
                           project_type: str | None = None) -> dict:
        return await tools.sync_project(db, path, project_id, project_name, project_type)

    @mcp.tool()
    async def update_worklog(project_id: str, action: str, target: dict | None = None,
                             payload: dict | None = None) -> dict:
        return await tools.update_worklog(db, project_id, action, target, payload)

    @mcp.tool()
    async def delete_project(project_id: str,
                             also_delete_assets_on_disk: bool = False) -> dict:
        return await tools.delete_project(db, project_id, also_delete_assets_on_disk)

    @mcp.tool()
    async def search(query: str, scope: dict | None = None, limit: int = 20) -> dict:
        return await tools.search(db, query, scope, limit)

    return mcp
