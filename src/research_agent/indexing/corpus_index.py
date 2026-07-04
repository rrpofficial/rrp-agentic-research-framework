"""Local document corpus index (SQLite FTS5), mtime-based incremental so
repeated research runs don't re-scan/re-convert an entire library every time.
Indexes already-converted plain text (produced by the convert/ modules),
never raw binaries directly.
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    path TEXT PRIMARY KEY,
    mtime REAL NOT NULL,
    indexed_at TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
    path UNINDEXED,
    content
);
"""


@dataclass(frozen=True)
class SearchHit:
    path: str
    snippet: str


def _connect(index_path: Path) -> sqlite3.Connection:
    index_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(index_path)
    conn.executescript(_SCHEMA)
    return conn


def needs_reindex(conn: sqlite3.Connection, path: Path) -> bool:
    row = conn.execute("SELECT mtime FROM documents WHERE path = ?", (str(path),)).fetchone()
    if row is None:
        return True
    return path.stat().st_mtime > row[0]


def index_document(index_path: Path, path: Path, content: str) -> None:
    conn = _connect(index_path)
    try:
        mtime = path.stat().st_mtime
        conn.execute("DELETE FROM documents WHERE path = ?", (str(path),))
        conn.execute("DELETE FROM documents_fts WHERE path = ?", (str(path),))
        conn.execute(
            "INSERT INTO documents (path, mtime, indexed_at) VALUES (?, ?, ?)",
            (str(path), mtime, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        )
        conn.execute("INSERT INTO documents_fts (path, content) VALUES (?, ?)", (str(path), content))
        conn.commit()
    finally:
        conn.close()


_SUPPORTED_SUFFIXES = {".md", ".txt", ".html", ".htm", ".pdf", ".epub"}


def extract_text_for_indexing(path: Path) -> str:
    """Best-effort plain-text extraction for search-index purposes only
    (not a fidelity-checked conversion -- that only matters for true-copy).
    """
    suffix = path.suffix.lower()
    if suffix in (".md", ".txt"):
        return path.read_text(encoding="utf-8", errors="replace")
    if suffix in (".html", ".htm"):
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")
        return soup.get_text(separator=" ")
    if suffix == ".pdf":
        from research_agent.convert.pdf_to_md import convert_pdf

        return convert_pdf(str(path)).raw_text
    if suffix == ".epub":
        from research_agent.convert.epub_to_md import extract_plain_text

        return extract_plain_text(str(path))
    raise ValueError(f"unsupported file type for indexing: {suffix}")


def index_corpus_dir(index_path: Path, corpus_dir: Path) -> dict[str, int]:
    """Walk corpus_dir and (re)index any file whose mtime has changed since
    it was last indexed. Returns counts for reporting.
    """
    conn = _connect(index_path)
    indexed = 0
    skipped = 0
    failed = 0
    try:
        for path in sorted(corpus_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in _SUPPORTED_SUFFIXES:
                continue
            if not needs_reindex(conn, path):
                skipped += 1
                continue
            try:
                text = extract_text_for_indexing(path)
            except Exception:
                failed += 1
                continue
            index_document(index_path, path, text)
            indexed += 1
    finally:
        conn.close()
    return {"indexed": indexed, "skipped": skipped, "failed": failed}


def search(index_path: Path, query: str, limit: int = 10) -> list[SearchHit]:
    if not index_path.exists():
        return []
    conn = _connect(index_path)
    try:
        # FTS5 query syntax is picky about bare special characters; quote the
        # whole query as a phrase-safe search term unless the caller already
        # supplied FTS operators.
        safe_query = query if any(op in query for op in ("AND", "OR", "NOT", '"')) else f'"{query}"'
        rows = conn.execute(
            """
            SELECT path, snippet(documents_fts, 1, '[', ']', '...', 12)
            FROM documents_fts
            WHERE documents_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (safe_query, limit),
        ).fetchall()
        return [SearchHit(path=row[0], snippet=row[1]) for row in rows]
    finally:
        conn.close()
