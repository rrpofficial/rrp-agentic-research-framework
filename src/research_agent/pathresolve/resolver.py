"""Filename sanitization used when turning a research topic/title into an
output markdown filename. The output *directory* itself is resolved and
validated host-side, in pure bash, before the container ever starts (see
bin/ra-resolve-output-path.sh) -- that script has no reason to touch
untrusted content and doesn't need a container. This module only guards
against a title string smuggling path-traversal or invalid characters into
the final filename once inside the already-sandboxed /output mount.
"""

from __future__ import annotations

import re

_UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def safe_filename(title: str, suffix: str = ".md", max_length: int = 150) -> str:
    cleaned = _UNSAFE.sub("", title).strip().strip(".")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        cleaned = "untitled"
    # Never allow the result to resolve to a parent-directory reference.
    cleaned = cleaned.replace("..", "")
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip()
    return f"{cleaned}{suffix}"
