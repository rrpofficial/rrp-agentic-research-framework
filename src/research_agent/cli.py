"""CLI entrypoint invoked inside the sandboxed container as
`uv run rrp-agentic-research-framework <subcommand> ...` by the bin/ra-*.sh wrapper scripts.

Every subcommand prints exactly one JSON object to stdout describing the
outcome. Exit code is non-zero only for argument errors or truly unhandled
exceptions; semantic outcomes (blocked/paywalled/ambiguous/fidelity_failed/
ok) are communicated via the JSON "status" field so callers can branch on
meaning, not just process exit codes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from research_agent.audit.logger import log_event
from research_agent.blocklist import base_feed
from research_agent.blocklist.checker import check as blocklist_check
from research_agent.config import load_paths
from research_agent.convert import epub_to_md, html_to_md, pdf_to_md, true_copy
from research_agent.fetch import web_fetcher
from research_agent.frontmatter.schema import build_frontmatter
from research_agent.frontmatter.writer import write_note
from research_agent.indexing import corpus_index


def _print(obj: dict) -> None:
    print(json.dumps(obj, ensure_ascii=False, default=str))


def cmd_check_blocklist(args: argparse.Namespace) -> int:
    paths = load_paths()
    verdict = blocklist_check(args.url, paths.blocklist_dir)
    log_event(paths.logs_dir, "blocklist_check", url=args.url, allowed=verdict.allowed,
              tier=verdict.tier, requires_confirmation=verdict.requires_confirmation)
    _print({
        "status": "ok",
        "allowed": verdict.allowed,
        "requires_confirmation": verdict.requires_confirmation,
        "tier": verdict.tier,
        "reason": verdict.reason,
    })
    return 0


def cmd_fetch_web(args: argparse.Namespace) -> int:
    paths = load_paths()
    try:
        text = web_fetcher.fetch_and_extract(args.url, paths.blocklist_dir, confirmed_typosquat=args.confirm_typosquat)
    except web_fetcher.BlockedError as exc:
        log_event(paths.logs_dir, "fetch_web_blocked", url=args.url, reason=exc.verdict.reason)
        _print({"status": "blocked", "reason": exc.verdict.reason})
        return 0
    except web_fetcher.ConfirmationRequiredError as exc:
        _print({"status": "confirmation_required", "reason": exc.verdict.reason})
        return 0
    except Exception as exc:
        _print({"status": "error", "reason": str(exc)})
        return 0

    log_event(paths.logs_dir, "fetch_web_ok", url=args.url)
    _print({"status": "ok", "url": args.url, "text": text})
    return 0


def cmd_convert_pdf(args: argparse.Namespace) -> int:
    conversion = pdf_to_md.convert_pdf(args.path)
    _print({
        "status": "ok",
        "markdown": conversion.markdown,
        "warnings": conversion.warnings,
        "page_count": conversion.page_count,
    })
    return 0


def cmd_convert_epub(args: argparse.Namespace) -> int:
    markdown = epub_to_md.convert_epub_file(args.path)
    _print({"status": "ok", "markdown": markdown})
    return 0


def cmd_convert_html(args: argparse.Namespace) -> int:
    markdown = html_to_md.convert_html_file(args.path)
    _print({"status": "ok", "markdown": markdown})
    return 0


def _index_path_for(paths, corpus_dir: Path, index_key: str | None) -> Path:
    # index_key is the sha256 (computed host-side, over the REAL host corpus
    # path) that the bin/ra-*.sh wrappers always pass -- since inside the
    # container corpus_dir is always the same mount point ("/corpus"),
    # hashing that string would collide across different host corpora.
    # Falls back to hashing corpus_dir itself for direct/non-container use.
    key = index_key or hashlib.sha256(str(corpus_dir).encode("utf-8")).hexdigest()
    return paths.logs_dir / f"corpus-index-{key[:16]}.sqlite3"


def cmd_index_corpus(args: argparse.Namespace) -> int:
    paths = load_paths()
    corpus_dir = Path(args.corpus_dir)
    index_path = _index_path_for(paths, corpus_dir, args.index_key)
    counts = corpus_index.index_corpus_dir(index_path, corpus_dir)
    _print({"status": "ok", "index_path": str(index_path), **counts})
    return 0


def cmd_search_corpus(args: argparse.Namespace) -> int:
    paths = load_paths()
    corpus_dir = Path(args.corpus_dir)
    index_path = _index_path_for(paths, corpus_dir, args.index_key)
    if not index_path.exists():
        _print({"status": "no_index", "reason": "run index-corpus for this corpus directory first"})
        return 0
    hits = corpus_index.search(index_path, args.query, limit=args.limit)
    _print({"status": "ok", "hits": [{"path": h.path, "snippet": h.snippet} for h in hits]})
    return 0


def cmd_true_copy(args: argparse.Namespace) -> int:
    paths = load_paths()
    is_url = args.source.startswith("http://") or args.source.startswith("https://")

    if is_url:
        result = true_copy.true_copy_url(
            args.source,
            paths.blocklist_dir,
            confirmed_typosquat=args.confirm_typosquat,
            confirmed_paywall_ok=args.confirm_paywall,
        )
    else:
        result = true_copy.true_copy_local_file(args.source)

    log_event(paths.logs_dir, "true_copy", source=args.source, status=result.status,
              fidelity_ratio=result.fidelity_ratio)

    if result.status != "ok":
        _print({
            "status": result.status,
            "reason": result.reason,
            "fidelity_ratio": result.fidelity_ratio,
        })
        return 0

    title = args.title or Path(args.source).name or args.source
    default_license_note = (
        "verified free/public per robots.txt + paywall heuristic" if is_url
        else "local file supplied directly by the user (network checks not applicable)"
    )
    metadata = build_frontmatter(
        note_type="true-copy",
        title=title,
        topic_slug=args.topic_slug,
        source_modality="true-copy",
        project=args.project,
        url=args.source if is_url else f"local:{args.source}",
        author=args.author,
        date_accessed=None,
        fidelity_check="pass",
        fidelity_method="whitespace/markup-normalized SequenceMatcher diff",
        checksum_source=result.checksum_source,
        checksum_output=result.checksum_output,
        license_note=args.license_note or default_license_note,
    )
    output_dir = Path(args.output_dir) if args.output_dir else paths.output_dir
    written_path = write_note(output_dir, title, metadata, result.markdown)

    _print({
        "status": "ok",
        "path": str(written_path),
        "fidelity_ratio": result.fidelity_ratio,
        "warnings": result.source_warnings or [],
    })
    return 0


def cmd_refresh_blocklist(args: argparse.Namespace) -> int:
    paths = load_paths()
    try:
        count = base_feed.refresh(paths.blocklist_dir)
    except Exception as exc:
        _print({"status": "error", "reason": str(exc)})
        return 0
    _print({"status": "ok", "domain_count": count})
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rrp-agentic-research-framework")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check-blocklist")
    p.add_argument("url")
    p.set_defaults(func=cmd_check_blocklist)

    p = sub.add_parser("fetch-web")
    p.add_argument("url")
    p.add_argument("--confirm-typosquat", action="store_true")
    p.set_defaults(func=cmd_fetch_web)

    p = sub.add_parser("convert-pdf")
    p.add_argument("path")
    p.set_defaults(func=cmd_convert_pdf)

    p = sub.add_parser("convert-epub")
    p.add_argument("path")
    p.set_defaults(func=cmd_convert_epub)

    p = sub.add_parser("convert-html")
    p.add_argument("path")
    p.set_defaults(func=cmd_convert_html)

    p = sub.add_parser("index-corpus")
    p.add_argument("corpus_dir")
    p.add_argument("--index-key", help="stable identifier for this corpus (the wrapper script passes a hash of the real host path)")
    p.set_defaults(func=cmd_index_corpus)

    p = sub.add_parser("search-corpus")
    p.add_argument("corpus_dir")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--index-key")
    p.set_defaults(func=cmd_search_corpus)

    p = sub.add_parser("true-copy")
    p.add_argument("source", help="URL or local file path")
    p.add_argument("--title")
    p.add_argument("--topic-slug", default="uncategorized")
    p.add_argument("--project")
    p.add_argument("--author")
    p.add_argument("--license-note")
    p.add_argument("--output-dir")
    p.add_argument("--confirm-typosquat", action="store_true")
    p.add_argument("--confirm-paywall", action="store_true")
    p.set_defaults(func=cmd_true_copy)

    p = sub.add_parser("refresh-blocklist")
    p.set_defaults(func=cmd_refresh_blocklist)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
