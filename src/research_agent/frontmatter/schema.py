"""Obsidian frontmatter schema -- generalized from the DPDPBookWork vault's
note-taxonomy convention (type/status/created/updated/project/tags/related)
but kept topic-agnostic: `project` is optional free text, never hardcoded,
and there's no fixed vault or folder structure this schema assumes.
"""

from __future__ import annotations

import time
from typing import Any, Literal

NoteType = Literal["research-note", "saved-link", "true-copy"]

_DEFAULT_STATUS = {
    "research-note": "to-process",
    "saved-link": "to-process",
    "true-copy": "done",
}


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def build_frontmatter(
    *,
    note_type: NoteType,
    title: str,
    topic_slug: str,
    source_modality: Literal["web", "offline", "true-copy", "mixed"],
    project: str | None = None,
    status: str | None = None,
    related: list[str] | None = None,
    **type_specific: Any,
) -> dict[str, Any]:
    """Build the core + type-specific frontmatter dict for a note.

    type_specific fields, by note_type:
      research-note: source_type ("primary"/"secondary"), feeds_into (list[str]),
                      sources (list[str])
      saved-link:    url, author, date_accessed, read_status
      true-copy:     url (or "local:<path>"), author, date_published/date_accessed,
                      fidelity_check, fidelity_method, checksum_source,
                      checksum_output, license_note
    """
    today = _today()
    tags = [f"topic/{topic_slug}", f"source/{source_modality}"]
    if extra_tags := type_specific.pop("extra_tags", None):
        tags.extend(extra_tags)

    fm: dict[str, Any] = {
        "title": title,
        "type": note_type,
        "status": status or _DEFAULT_STATUS[note_type],
        "created": today,
        "updated": today,
        "project": project,
        "tags": tags,
        "related": related or [],
        "source_modality": source_modality,
    }
    fm.update(type_specific)
    return fm
