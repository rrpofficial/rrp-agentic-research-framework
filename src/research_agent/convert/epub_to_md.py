"""Deterministic EPUB -> Markdown conversion via pandoc (handles the EPUB
container/XHTML-internals natively, no LLM involved).
"""

from __future__ import annotations

import ebooklib
import pypandoc
from bs4 import BeautifulSoup
from ebooklib import epub


def convert_epub_file(path: str) -> str:
    return pypandoc.convert_file(path, to="gfm", format="epub", extra_args=["--wrap=preserve"])


def extract_plain_text(path: str) -> str:
    """Independently extract the book's raw visible text (via ebooklib +
    BeautifulSoup, bypassing pandoc entirely) so it can serve as the ground
    truth for a true-copy fidelity check against pandoc's markdown output.
    """
    book = epub.read_epub(path)
    chunks: list[str] = []
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        soup = BeautifulSoup(item.get_content(), "lxml")
        chunks.append(soup.get_text(separator=" "))
    return "\n".join(chunks)
