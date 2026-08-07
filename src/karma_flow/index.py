from __future__ import annotations

from .errors import NotFoundError
from .models import Worklog, WorklogSection


def flatten_sections(worklog: Worklog) -> list[tuple[list[str], WorklogSection]]:
    out: list[tuple[list[str], WorklogSection]] = []

    def walk(sections: list[WorklogSection], prefix: list[str]) -> None:
        for section in sections:
            path = prefix + [section.sectionId]
            out.append((path, section))
            walk(section.subSections, path)

    walk(worklog.sections, [])
    return out


def find_section(worklog: Worklog, ids: list[str]) -> WorklogSection:
    if not ids:
        raise NotFoundError("Empty section path")
    current = worklog.sections
    section: WorklogSection | None = None
    for sid in ids:
        section = next((s for s in current if s.sectionId == sid), None)
        if section is None:
            raise NotFoundError(f"Section not found: {'/'.join(ids)}")
        current = section.subSections
    assert section is not None
    return section


def remove_section(worklog: Worklog, ids: list[str]) -> None:
    if not ids:
        raise NotFoundError("Empty section path")
    if len(ids) == 1:
        before = len(worklog.sections)
        worklog.sections = [s for s in worklog.sections if s.sectionId != ids[0]]
        if len(worklog.sections) == before:
            raise NotFoundError(f"Section not found: {'/'.join(ids)}")
        return
    parent = find_section(worklog, ids[:-1])
    before = len(parent.subSections)
    parent.subSections = [s for s in parent.subSections if s.sectionId != ids[-1]]
    if len(parent.subSections) == before:
        raise NotFoundError(f"Section not found: {'/'.join(ids)}")


def section_dict(section: WorklogSection) -> dict:
    return {
        "sectionId": section.sectionId,
        "heading": section.heading,
        "contentType": section.contentType,
        "content": section.content,
        "order": section.order,
        "subSections": [section_dict(s) for s in section.subSections],
    }


def section_location(ids: list[str]) -> str:
    return "sections/" + "/".join(ids)


def asset_ref(asset_id: str) -> str:
    return f"assets://{asset_id}"
