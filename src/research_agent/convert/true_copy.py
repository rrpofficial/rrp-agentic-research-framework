"""Orchestrates a single true-copy request end-to-end: safety checks, robots
and paywall checks, deterministic conversion, and the mandatory fidelity
self-check -- all in plain application code, with no LLM anywhere in this
codepath. A note is only ever produced when status == "ok".
"""

from __future__ import annotations

import hashlib
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from research_agent.blocklist.checker import check as blocklist_check
from research_agent.convert import epub_to_md, html_to_md, pdf_to_md
from research_agent.fetch import paywall, web_fetcher
from research_agent.fidelity import diff_check, normalize

Status = Literal[
    "ok", "blocked", "confirmation_required", "robots_disallowed",
    "paywalled", "ambiguous", "fidelity_failed", "error",
]


@dataclass(frozen=True)
class TrueCopyResult:
    status: Status
    reason: str
    markdown: str | None = None
    fidelity_ratio: float | None = None
    checksum_source: str | None = None
    checksum_output: str | None = None
    source_warnings: list[str] | None = None


def _sha256(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def true_copy_url(
    url: str,
    blocklist_dir: Path,
    *,
    confirmed_typosquat: bool = False,
    confirmed_paywall_ok: bool = False,
) -> TrueCopyResult:
    verdict = blocklist_check(url, blocklist_dir)
    if not verdict.allowed and not (verdict.requires_confirmation and confirmed_typosquat):
        status: Status = "confirmation_required" if verdict.requires_confirmation else "blocked"
        return TrueCopyResult(status=status, reason=verdict.reason)

    if not web_fetcher.check_robots_allowed(url):
        return TrueCopyResult(status="robots_disallowed", reason=f"robots.txt disallows fetching {url}")

    try:
        raw = web_fetcher.fetch_raw(url, blocklist_dir, confirmed_typosquat=confirmed_typosquat)
    except web_fetcher.BlockedError as exc:
        return TrueCopyResult(status="blocked", reason=exc.verdict.reason)
    except web_fetcher.ConfirmationRequiredError as exc:
        return TrueCopyResult(status="confirmation_required", reason=exc.verdict.reason)
    except Exception as exc:  # network/HTTP errors
        return TrueCopyResult(status="error", reason=str(exc))

    if "html" in raw.content_type or raw.content_type == "":
        html_text = raw.content.decode("utf-8", errors="replace")

        pw = paywall.check(raw.final_url, html_text)
        if pw.verdict == "paywalled":
            return TrueCopyResult(status="paywalled", reason=pw.reason)
        if pw.verdict == "ambiguous" and not confirmed_paywall_ok:
            return TrueCopyResult(status="ambiguous", reason=pw.reason)

        markdown = html_to_md.convert_html_string(html_text)
        source_norm = normalize.normalize_html_source(html_text)
        output_norm = normalize.normalize_markdown_output(markdown)
        source_checksum = _sha256(html_text)
        warnings: list[str] = []

    elif "pdf" in raw.content_type:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=True) as tmp:
            tmp.write(raw.content)
            tmp.flush()
            conversion = pdf_to_md.convert_pdf(tmp.name)
        markdown = conversion.markdown
        source_norm = normalize.normalize_plain_text(conversion.raw_text)
        output_norm = normalize.normalize_markdown_output(markdown)
        source_checksum = _sha256(raw.content)
        warnings = conversion.warnings

    elif "text/plain" in raw.content_type or "text/markdown" in raw.content_type:
        # Already plain text/markdown -- the "conversion" is the identity
        # function, which is the most literal true-copy case there is.
        markdown = raw.content.decode("utf-8", errors="replace")
        source_norm = normalize.normalize_plain_text(markdown)
        output_norm = normalize.normalize_plain_text(markdown)
        source_checksum = _sha256(raw.content)
        warnings = []

    else:
        return TrueCopyResult(
            status="error",
            reason=f"unsupported content-type '{raw.content_type}' for true-copy conversion",
        )

    result = diff_check.check(source_norm, output_norm)
    if not result.passed:
        return TrueCopyResult(
            status="fidelity_failed",
            reason=f"fidelity check failed (ratio={result.ratio:.4f} < {diff_check.PASS_THRESHOLD}): {result.diff_sample}",
            fidelity_ratio=result.ratio,
        )

    return TrueCopyResult(
        status="ok",
        reason="fidelity check passed",
        markdown=markdown,
        fidelity_ratio=result.ratio,
        checksum_source=source_checksum,
        checksum_output=_sha256(markdown),
        source_warnings=warnings,
    )


def true_copy_local_file(path: str) -> TrueCopyResult:
    """True-copy for a local file the user already has (PDF or EPUB) --
    no network/blocklist involvement, but the same deterministic conversion
    and mandatory fidelity check apply.
    """
    file_path = Path(path)
    suffix = file_path.suffix.lower()

    if suffix == ".pdf":
        conversion = pdf_to_md.convert_pdf(str(file_path))
        markdown = conversion.markdown
        source_norm = normalize.normalize_plain_text(conversion.raw_text)
        source_checksum = _sha256(file_path.read_bytes())
        warnings = conversion.warnings
    elif suffix == ".epub":
        markdown = epub_to_md.convert_epub_file(str(file_path))
        source_norm = normalize.normalize_plain_text(epub_to_md.extract_plain_text(str(file_path)))
        source_checksum = _sha256(file_path.read_bytes())
        warnings = []
    elif suffix in (".html", ".htm"):
        html_text = file_path.read_text(encoding="utf-8", errors="replace")
        markdown = html_to_md.convert_html_string(html_text)
        source_norm = normalize.normalize_html_source(html_text)
        source_checksum = _sha256(html_text)
        warnings = []
    else:
        return TrueCopyResult(status="error", reason=f"unsupported local file type '{suffix}' for true-copy")

    output_norm = normalize.normalize_markdown_output(markdown)
    result = diff_check.check(source_norm, output_norm)
    if not result.passed:
        return TrueCopyResult(
            status="fidelity_failed",
            reason=f"fidelity check failed (ratio={result.ratio:.4f} < {diff_check.PASS_THRESHOLD}): {result.diff_sample}",
            fidelity_ratio=result.ratio,
        )

    return TrueCopyResult(
        status="ok",
        reason="fidelity check passed",
        markdown=markdown,
        fidelity_ratio=result.ratio,
        checksum_source=source_checksum,
        checksum_output=_sha256(markdown),
        source_warnings=warnings,
    )
