"""Deterministic PDF -> Markdown conversion via pymupdf4llm. Despite the name,
pymupdf4llm does no language-model inference -- it's a purely programmatic
layout-aware text extractor that happens to format its output for LLM
consumption. No LLM is ever in this codepath.

Fidelity caveat: this only produces a trustworthy word-for-word "true copy"
for PDFs with a real text layer. Scanned/image-only pages have no extractable
text and would require OCR (which is inherently probabilistic) -- such pages
are flagged in `warnings` rather than silently claimed as verbatim.
"""

from __future__ import annotations

from dataclasses import dataclass

import pymupdf
import pymupdf4llm

_MIN_CHARS_PER_PAGE = 10


@dataclass(frozen=True)
class PdfConversion:
    markdown: str
    raw_text: str
    warnings: list[str]
    page_count: int


def convert_pdf(path: str) -> PdfConversion:
    markdown = pymupdf4llm.to_markdown(path)

    warnings: list[str] = []
    page_texts: list[str] = []
    doc = pymupdf.open(path)
    try:
        page_count = doc.page_count
        for page_index in range(page_count):
            page = doc.load_page(page_index)
            text = page.get_text()
            page_texts.append(text)
            if len(text.strip()) < _MIN_CHARS_PER_PAGE:
                warnings.append(
                    f"page {page_index + 1} has little/no extractable text layer "
                    "(likely scanned image) -- OCR would be required, so this page "
                    "cannot be certified as a verbatim true-copy"
                )
    finally:
        doc.close()

    return PdfConversion(markdown=markdown, raw_text="\n".join(page_texts), warnings=warnings, page_count=page_count)
