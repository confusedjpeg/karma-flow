from karma_flow import tools
from karma_flow.models import Project, Worklog, WorklogSection


def _seed_project(db, pid="p1"):
    db.projects.insert_one(
        Project(projectId=pid, name=pid.upper(), rootPath=f"/tmp/{pid}").model_dump()
    )


def _seed_wl(db, pid="p1"):
    _seed_project(db, pid)
    db.worklogs.insert_one(Worklog(projectId=pid, sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="old",
                       subSections=[
                           WorklogSection(sectionId="implementation", heading="Impl", content="x"),
                       ]),
    ]).model_dump())


async def test_append_section(db):
    _seed_wl(db)
    result = await tools.update_worklog(
        db, "p1", "append_section", None,
        {"sectionId": "setup", "heading": "Setup", "content": "pip install"})
    assert result["ok"]
    doc = db.worklogs.find_one({"projectId": "p1"})
    assert [s["sectionId"] for s in doc["sections"]] == ["solution", "setup"]


async def test_update_section_content(db):
    _seed_wl(db)
    await tools.update_worklog(db, "p1", "update_section", {"sectionId": "solution"},
                               {"content": "new"})
    doc = db.worklogs.find_one({"projectId": "p1"})
    assert doc["sections"][0]["content"] == "new"


async def test_update_nested_subsection(db):
    _seed_wl(db)
    await tools.update_worklog(db, "p1", "update_section",
                               {"sectionId": "solution", "subsectionPath": "implementation"},
                               {"content": "y"})
    doc = db.worklogs.find_one({"projectId": "p1"})
    assert doc["sections"][0]["subSections"][0]["content"] == "y"


async def test_delete_section(db):
    _seed_wl(db)
    await tools.update_worklog(db, "p1", "delete_section", {"sectionId": "solution"}, None)
    doc = db.worklogs.find_one({"projectId": "p1"})
    assert doc["sections"] == []


async def test_update_unknown_action(db):
    _seed_wl(db)
    try:
        await tools.update_worklog(db, "p1", "bogus", None, None)
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
        return
    raise AssertionError("expected InvalidInputError")


async def test_update_worklog_creates_missing_log(db):
    from karma_flow.models import Project

    db.projects.insert_one(Project(projectId="p1", name="P1", rootPath="/tmp/p1").model_dump())
    result = await tools.update_worklog(db, "p1", "append_section", None,
                                        {"sectionId": "setup", "heading": "Setup"})
    assert result["ok"]
    assert db.worklogs.count_documents({"projectId": "p1"}) == 1


async def test_update_worklog_unknown_project_raises_not_found(db):
    try:
        await tools.update_worklog(db, "ghost", "append_section", None,
                                   {"sectionId": "setup", "heading": "Setup"})
    except Exception as exc:
        assert getattr(exc, "code", None) == "not_found"
    else:
        raise AssertionError("expected NotFoundError")
    assert db.worklogs.count_documents({"projectId": "ghost"}) == 0


async def test_update_section_missing_target_raises(db):
    from karma_flow.models import Project

    db.projects.insert_one(Project(projectId="p1", name="P1", rootPath="/tmp/p1").model_dump())
    db.worklogs.insert_one(Worklog(projectId="p1").model_dump())
    try:
        await tools.update_worklog(db, "p1", "update_section", {}, {"content": "x"})
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
    else:
        raise AssertionError("expected InvalidInputError")


async def test_update_section_rejects_invalid_content_type(db):
    _seed_wl(db)
    try:
        await tools.update_worklog(db, "p1", "update_section", {"sectionId": "solution"},
                                   {"contentType": "docx"})
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
    else:
        raise AssertionError("expected InvalidInputError")
    # doc must still be readable and unchanged
    doc = await tools.read_worklog(db, "p1")
    assert doc["sections"][0]["contentType"] == "markdown"


async def test_append_duplicate_section_rejected(db):
    _seed_wl(db)
    try:
        await tools.update_worklog(db, "p1", "append_section", None,
                                   {"sectionId": "solution", "heading": "dup"})
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
    else:
        raise AssertionError("expected InvalidInputError")
    assert len(db.worklogs.find_one({"projectId": "p1"})["sections"]) == 1


async def test_append_backlog(db):
    _seed_project(db)
    result = await tools.update_worklog(db, "p1", "append_backlog", None,
                                        {"type": "session", "summary": "did a thing",
                                         "tags": ["x"], "details": "details here"})
    assert result["ok"]
    entry = db.backlogs.find_one({"projectId": "p1"})
    assert entry["summary"] == "did a thing"
    assert entry["tags"] == ["x"]


async def test_backlog_entry_ids_increment(db):
    _seed_project(db)
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "a"})
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "b"})
    ids = [e["entryId"] for e in db.backlogs.find({"projectId": "p1"}).sort("entryId", 1)]
    assert ids == ["bl-p1-0001", "bl-p1-0002"]


async def test_update_backlog(db):
    _seed_project(db)
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "a"})
    first = db.backlogs.find_one({"projectId": "p1"})
    result = await tools.update_worklog(db, "p1", "update_backlog",
                                        {"entryId": first["entryId"]}, {"summary": "renamed"})
    assert result["ok"]
    assert db.backlogs.find_one({"entryId": first["entryId"]})["summary"] == "renamed"


async def test_delete_backlog(db):
    _seed_project(db)
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "a"})
    first = db.backlogs.find_one({"projectId": "p1"})
    await tools.update_worklog(db, "p1", "delete_backlog", {"entryId": first["entryId"]}, None)
    assert db.backlogs.count_documents({"projectId": "p1"}) == 0


async def test_delete_missing_backlog_raises_not_found(db):
    _seed_project(db)
    try:
        await tools.update_worklog(db, "p1", "delete_backlog", {"entryId": "nope"}, None)
    except Exception as exc:
        assert getattr(exc, "code", None) == "not_found"
        return
    raise AssertionError("expected NotFoundError")


async def test_update_backlog_rejects_invalid_type(db):
    _seed_project(db)
    await tools.update_worklog(db, "p1", "append_backlog", None, {"type": "note", "summary": "a"})
    first = db.backlogs.find_one({"projectId": "p1"})
    try:
        await tools.update_worklog(db, "p1", "update_backlog",
                                   {"entryId": first["entryId"]}, {"type": "epic"})
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
    else:
        raise AssertionError("expected InvalidInputError")
    assert db.backlogs.find_one({"entryId": first["entryId"]})["type"] == "note"


async def test_append_backlog_missing_type_raises(db):
    _seed_project(db)
    try:
        await tools.update_worklog(db, "p1", "append_backlog", None, {"summary": "no type"})
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
    else:
        raise AssertionError("expected InvalidInputError")
    assert db.backlogs.count_documents({"projectId": "p1"}) == 0


async def test_next_entry_id_survives_foreign_entries(db):
    _seed_project(db)
    db.backlogs.insert_one({"projectId": "p1", "entryId": "weird-nonsense",
                            "timestamp": None, "type": "note", "summary": "x"})
    result = await tools.update_worklog(db, "p1", "append_backlog", None,
                                        {"type": "note", "summary": "y"})
    assert result["ok"]
    assert result["entryId"] == "bl-p1-0001"
