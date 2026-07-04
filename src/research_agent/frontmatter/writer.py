"""Writes a frontmatter dict + markdown body to a file inside the resolved
output directory, using python-frontmatter for correct YAML serialization
and pathresolve.resolver for filename safety.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import frontmatter as fm_lib

from research_agent.pathresolve.resolver import safe_filename


def write_note(output_dir: Path, title: str, metadata: dict[str, Any], body: str) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    filename = safe_filename(title)
    target = output_dir / filename

    # Avoid clobbering an existing note with the same title -- suffix instead.
    counter = 2
    while target.exists():
        stem = safe_filename(title, suffix="")
        target = output_dir / f"{stem} ({counter}).md"
        counter += 1

    post = fm_lib.Post(body, **metadata)
    target.write_bytes(fm_lib.dumps(post).encode("utf-8"))
    return target
