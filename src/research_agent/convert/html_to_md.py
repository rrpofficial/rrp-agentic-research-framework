"""Deterministic, non-LLM HTML -> Markdown conversion via pandoc. Pandoc does
a mechanical structural conversion (tags -> markdown syntax) and never
paraphrases or reinterprets content, which is why it's used for the true-copy
codepath instead of any heuristic "readability" extractor.
"""

from __future__ import annotations

import pypandoc


def convert_html_string(html_text: str) -> str:
    return pypandoc.convert_text(html_text, to="gfm", format="html", extra_args=["--wrap=preserve"])


def convert_html_file(path: str) -> str:
    return pypandoc.convert_file(path, to="gfm", format="html", extra_args=["--wrap=preserve"])
