from karma_flow.server import create_server


def test_server_registers_seven_tools(db):
    mcp = create_server(db)
    tool_manager = mcp._tool_manager
    names = {t.name for t in tool_manager.list_tools()}
    assert names == {
        "list_projects", "read_project_index", "read_worklog",
        "sync_project", "update_worklog", "delete_project", "search",
    }
