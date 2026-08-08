import shutil
from pathlib import Path

import pytest

from karma_flow import tools

FIXTURES = Path(__file__).parent / "fixtures"

KEYWORDS = {"web-app": "widget", "cli-tool": "beep", "data-science": "latent"}


@pytest.mark.parametrize("fixture,keyword", list(KEYWORDS.items()))
async def test_full_project_round_trip(db, tmp_path, fixture, keyword):
    root = tmp_path / fixture
    shutil.copytree(FIXTURES / fixture, root)
    sync = await tools.sync_project(db, str(root))
    project_id = sync["projectId"]
    assert sync["projectType"]

    listed = await tools.list_projects(db)
    assert any(p["projectId"] == project_id for p in listed["projects"])

    await tools.update_worklog(db, project_id, "append_section", None, {
        "sectionId": "problem-statement",
        "heading": "Problem Statement",
        "content": f"This project deals with {keyword} widgets and uses precise language.",
    })

    found = await tools.search(db, keyword, scope={"projectId": project_id})
    assert found["results"]

    hit = found["results"][0]
    assert keyword in hit["snippet"]
    if hit["index"] == "worklog" and hit["location"].startswith("sections/"):
        parts = hit["location"].split("/")
        wl = await tools.read_worklog(db, project_id, section_id=parts[1],
                                      subsection_path="/".join(parts[2:]) or None)
        assert keyword in wl["content"]

    idx = await tools.read_project_index(db, project_id)
    assert idx["worklog"]["sectionTree"]
    assert idx["code"]["fileCount"] > 0

    wl = await tools.read_worklog(db, project_id, section_id="problem-statement")
    assert keyword in wl["content"]

    await tools.update_worklog(db, project_id, "append_backlog", None, {
        "type": "session", "summary": f"worked on {fixture}",
    })
    back = await tools.search(db, fixture.split("-")[0],
                              scope={"projectId": project_id, "index": "backlog"})
    assert back["results"]
    idx2 = await tools.read_project_index(db, project_id)
    assert idx2["backlog"]["entryCount"] == 1

    deleted = await tools.delete_project(db, project_id)
    assert deleted["removed"]["projects"] == 1
    assert deleted["removed"]["worklogs"] == 1
    assert deleted["removed"]["backlogs"] == 1
    for coll in ("projects", "worklogs", "backlogs", "assets", "code_index"):
        assert db[coll].count_documents({"projectId": project_id}) == 0
