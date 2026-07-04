"""Text normalization used solely to compare "does the converted markdown
contain the same words as the source, modulo formatting" -- never to alter
what gets written to disk. Case is preserved deliberately (a true-copy claim
must not silently accept a case change); only whitespace and structural
markup are normalized away.
"""

from __future__ import annotations

import html
import re

from bs4 import BeautifulSoup

# Markup markers are matched with a negative lookbehind for a preceding
# backslash so a pandoc-escaped literal character (e.g. `5\*3`) is left
# alone here and only unescaped afterward by _MD_ESCAPE -- stripping first
# and unescaping second (in that order) would otherwise be ambiguous: once
# unescaped, a literal "*" is indistinguishable from emphasis syntax and a
# second markup-stripping pass would incorrectly eat it.
_MD_MARKUP = re.compile(
    r"(^#{1,6}\s*|(?<!\\)\*\*|(?<!\\)\*|(?<!\\)__|(?<!\\)_|(?<!\\)`{1,3}"
    r"|^>\s*|^[-*+]\s+|^\d+\.\s+|^\|.*\|$|^-{3,}$)",
    re.MULTILINE,
)
_MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_MD_ESCAPE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!])")
_WHITESPACE = re.compile(r"\s+")
# HTML text-node extraction inserts a separator space at every tag boundary
# (e.g. `<a>link</a>.` -> "link ."), which markdown's inline syntax never
# does (`[link](url).` -> "link."). That's an extraction artifact, not a
# real content difference, so a space immediately before punctuation is
# collapsed away on both sides equally.
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:!?)\]])")


def normalize_whitespace(text: str) -> str:
    text = _WHITESPACE.sub(" ", text).strip()
    return _SPACE_BEFORE_PUNCT.sub(r"\1", text)


def normalize_html_source(raw_html: str) -> str:
    """Extract the visible text content of an HTML document, stripped of all
    markup, for comparison against a converted markdown's normalized text.
    """
    soup = BeautifulSoup(raw_html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator=" ")
    return normalize_whitespace(html.unescape(text))


def normalize_markdown_output(markdown_text: str) -> str:
    """Strip markdown structural syntax (headers, emphasis, list/table
    markers, link syntax -> link text only) so the remaining prose can be
    diffed against normalize_html_source()'s output word-for-word.
    """
    text = _MD_LINK.sub(r"\1", markdown_text)
    text = _MD_MARKUP.sub("", text)
    # Undo pandoc-style backslash-escaping of markdown special characters
    # (e.g. `5\*3` -> `5*3`) AFTER markup stripping, once there's no risk of
    # the now-bare literal character being mistaken for syntax.
    text = _MD_ESCAPE.sub(r"\1", text)
    return normalize_whitespace(text)


def normalize_plain_text(text: str) -> str:
    return normalize_whitespace(text)
