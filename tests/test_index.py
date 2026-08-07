import pytest

from karma_flow.errors import NotFoundError
from karma_flow.index import asset_ref, find_section, flatten_sections, remove_section, section_dict
from karma_flow.models import Worklog, WorklogSection


def make_worklog():
    return Worklog(projectId="p1", sections=[
        WorklogSection(sectionId="solution", heading="Solution", content="a",
                       subSections=[
                           WorklogSection(sectionId="implementation", heading="Impl",
                                          content="b")]),
        WorklogSection(sectionId="setup", heading="Setup", content="c"),
    ])


def test_flatten_sections_returns_paths():
    wl = make_worklog()
    paths = [p for p, _ in flatten_sections(wl)]
    assert paths == [["solution"], ["solution", "implementation"], ["setup"]]


def test_find_section_by_path():
    wl = make_worklog()
    assert find_section(wl, ["solution", "implementation"]).content == "b"


def test_find_section_missing_raises_not_found():
    wl = make_worklog()
    with pytest.raises(NotFoundError):
        find_section(wl, ["solution", "nope"])


def test_remove_section_top_level():
    wl = make_worklog()
    remove_section(wl, ["setup"])
    assert [s.sectionId for s in wl.sections] == ["solution"]


def test_remove_section_nested():
    wl = make_worklog()
    remove_section(wl, ["solution", "implementation"])
    assert wl.sections[0].subSections == []


def test_remove_section_missing_raises_not_found():
    wl = make_worklog()
    with pytest.raises(NotFoundError):
        remove_section(wl, ["nope"])


def test_remove_section_nested_missing_raises_not_found():
    wl = make_worklog()
    with pytest.raises(NotFoundError):
        remove_section(wl, ["solution", "nope"])
    assert len(wl.sections) == 2


def test_section_dict_shape():
    wl = make_worklog()
    d = section_dict(wl.sections[0])
    assert d["sectionId"] == "solution"
    assert d["subSections"][0]["sectionId"] == "implementation"


def test_asset_ref():
    assert asset_ref("as-1") == "assets://as-1"
