"""MCP server exposing the deterministic tool layer -- never the LLM-reasoning
subagents -- so any MCP-compatible agentic framework (not just this Claude
Code plugin) can call the same sandboxed, blocklist-enforced capabilities.

Each tool shells out to the corresponding bin/ra-*.sh wrapper script, which
is exactly what the Claude Code subagents' Bash tool calls invoke -- there is
no separate/duplicated logic path for external callers vs. this plugin.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("rrp-agentic-research-framework")


def _ra_home() -> Path:
    return Path(os.environ.get("RA_HOME", "~/.local/share/rrp-agentic-research-framework")).expanduser()


def _run_wrapper(script: str, *args: str) -> dict:
    script_path = _ra_home() / "bin" / script
    proc = subprocess.run(
        [str(script_path), *args],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        return {"status": "error", "reason": f"{script} exited {proc.returncode}: {proc.stderr.strip()[-2000:]}"}
    last_line = next((line for line in reversed(proc.stdout.splitlines()) if line.strip()), "")
    try:
        return json.loads(last_line)
    except json.JSONDecodeError:
        return {"status": "error", "reason": f"could not parse {script} output: {proc.stdout[-2000:]}"}


@mcp.tool()
def check_url_safety(url: str) -> dict:
    """Check a URL against the base malware/phishing feed, the static piracy
    supplement, and the user's live-editable custom blocklist, plus .onion
    and typosquat heuristics. Returns allowed/requires_confirmation/tier/reason.
    """
    return _run_wrapper("ra-blocklist-check.sh", url)


@mcp.tool()
def fetch_web_page_raw(url: str, confirm_typosquat: bool = False) -> dict:
    """Fetch a web page and return its distilled main-content text (via
    trafilatura), enforced by the safety gate. No LLM involved in extraction.
    """
    args = [url]
    if confirm_typosquat:
        args.append("--confirm-typosquat")
    return _run_wrapper("ra-fetch-web.sh", *args)


@mcp.tool()
def convert_pdf_to_markdown(path: str) -> dict:
    """Deterministically convert a local PDF file to Markdown (pymupdf4llm),
    flagging any pages that lack a real text layer (would need OCR)."""
    return _run_wrapper("ra-convert-pdf.sh", path)


@mcp.tool()
def convert_epub_to_markdown(path: str) -> dict:
    """Deterministically convert a local EPUB file to Markdown via pandoc."""
    return _run_wrapper("ra-convert-epub.sh", path)


@mcp.tool()
def convert_html_to_markdown(path: str) -> dict:
    """Deterministically convert a local HTML file to Markdown via pandoc."""
    return _run_wrapper("ra-convert-html.sh", path)


@mcp.tool()
def true_copy_source(
    source: str,
    topic_slug: str = "uncategorized",
    title: str | None = None,
    output_dir: str | None = None,
    confirm_typosquat: bool = False,
    confirm_paywall: bool = False,
) -> dict:
    """Produce a verbatim, non-LLM, fidelity-checked markdown copy of a public
    URL or local file (PDF/EPUB/HTML) and write it as an Obsidian-ready note.
    Refuses on blocklist hit, robots.txt disallow, detected paywall, or a
    failed word-for-word fidelity check -- never silently degrades to a
    paraphrase.
    """
    args = [source, "--topic-slug", topic_slug]
    if title:
        args += ["--title", title]
    if output_dir:
        args += ["--output-dir", output_dir]
    if confirm_typosquat:
        args.append("--confirm-typosquat")
    if confirm_paywall:
        args.append("--confirm-paywall")
    return _run_wrapper("ra-true-copy.sh", *args)


@mcp.tool()
def index_local_corpus(corpus_dir: str) -> dict:
    """(Re)build the local search index for a document corpus directory
    (PDF/EPUB/Markdown/text/HTML), incrementally -- only changed files are
    re-processed."""
    return _run_wrapper("ra-index-corpus.sh", corpus_dir)


@mcp.tool()
def search_local_corpus(corpus_dir: str, query: str, limit: int = 10) -> dict:
    """Full-text search an already-indexed local document corpus."""
    return _run_wrapper("ra-search-corpus.sh", corpus_dir, query, "--limit", str(limit))


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
