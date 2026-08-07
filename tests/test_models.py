import pytest
from pydantic import ValidationError

from karma_flow.errors import InvalidInputError, NotFoundError
from karma_flow.models import BacklogEntry, Worklog, WorklogSection


def test_worklog_with_nested_sections():
    wl = Worklog(projectId="p1", sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="uses jwt",
                       subSections=[WorklogSection(sectionId="implementation", heading="Impl")]),
    ])
    assert wl.sections[0].subSections[0].sectionId == "implementation"


def test_worklog_defaults():
    wl = Worklog(projectId="p1")
    assert wl.title == "work_log.html"
    assert wl.sourceFormat == "html"


def test_section_depth_limit_enforced():
    leaf = WorklogSection(sectionId="l", heading="leaf")
    for _ in range(4):
        leaf = WorklogSection(sectionId="w", heading="wrap", subSections=[leaf])
    with pytest.raises(ValidationError):
        WorklogSection(sectionId="w", heading="wrap", subSections=[leaf])


def test_backlog_entry_requires_type_and_summary():
    with pytest.raises(ValidationError):
        BacklogEntry(entryId="bl-p1-0001", projectId="p1", type="session")


def test_error_types_carry_codes():
    e = NotFoundError("nope")
    assert e.code == "not_found"
    i = InvalidInputError("bad")
    assert i.code == "invalid_input"


def test_code_index_accepts_dict_files():
    from karma_flow.models import CodeIndex

    idx = CodeIndex(projectId="p1", rootPath="/tmp/p1", files=[
        {"path": "src/a.py", "language": "python", "sizeBytes": 1,
         "lastModified": None, "sha256": "b" * 64},
    ])
    assert idx.files[0]["path"] == "src/a.py"
    assert idx.files[0]["language"] == "python"
