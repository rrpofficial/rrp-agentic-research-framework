"""All outbound HTTP fetching funnels through this module so the safety gate
(blocklist checker) is applied exactly once, consistently, for both the
distilled-research path (fetch_and_extract) and the verbatim true-copy path
(fetch_raw). Every call checks the requested URL *and* the final URL after
redirects -- a blocked domain cannot hide behind an allowed shortener.
"""

from __future__ import annotations

import urllib.robotparser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
import trafilatura

from research_agent.blocklist.checker import Verdict, check

_USER_AGENT = "rrp-agentic-research-framework/0.1 (+https://github.com/rrp-nexus/rrp-agentic-research-framework)"
_TIMEOUT = 20


class BlockedError(Exception):
    def __init__(self, verdict: Verdict):
        self.verdict = verdict
        super().__init__(verdict.reason)


class ConfirmationRequiredError(Exception):
    def __init__(self, verdict: Verdict):
        self.verdict = verdict
        super().__init__(verdict.reason)


def _enforce(url: str, blocklist_dir: Path, allow_soft_block: bool) -> Verdict:
    verdict = check(url, blocklist_dir)
    if not verdict.allowed:
        if verdict.requires_confirmation and allow_soft_block:
            return verdict
        if verdict.requires_confirmation:
            raise ConfirmationRequiredError(verdict)
        raise BlockedError(verdict)
    return verdict


@dataclass(frozen=True)
class RawFetch:
    content: bytes
    content_type: str
    final_url: str


def fetch_raw(url: str, blocklist_dir: Path, confirmed_typosquat: bool = False) -> RawFetch:
    """Fetch raw bytes with no parsing/interpretation -- used by the
    true-copy pipeline, which must never route content through an LLM.
    """
    _enforce(url, blocklist_dir, allow_soft_block=confirmed_typosquat)
    response = requests.get(url, headers={"User-Agent": _USER_AGENT}, timeout=_TIMEOUT, allow_redirects=True)
    response.raise_for_status()
    # Re-check the final URL after redirects.
    _enforce(response.url, blocklist_dir, allow_soft_block=confirmed_typosquat)
    content_type = response.headers.get("Content-Type", "").split(";")[0].strip()
    return RawFetch(content=response.content, content_type=content_type, final_url=response.url)


def fetch_and_extract(url: str, blocklist_dir: Path, confirmed_typosquat: bool = False) -> str:
    """Fetch a page and return distilled main-content text for the
    web-researcher's research notes (summarization happens later, by the
    LLM, from this extracted text -- this function itself does no rewriting).
    """
    raw = fetch_raw(url, blocklist_dir, confirmed_typosquat=confirmed_typosquat)
    extracted = trafilatura.extract(raw.content, url=raw.final_url, include_links=True)
    if not extracted:
        raise ValueError(f"trafilatura could not extract main content from {raw.final_url}")
    return extracted


def check_robots_allowed(url: str) -> bool:
    parsed = urlparse(url)
    robots_url = urljoin(f"{parsed.scheme}://{parsed.netloc}", "/robots.txt")
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(robots_url)
    try:
        parser.read()
    except Exception:
        # robots.txt unreachable/malformed -- fail open on *this specific
        # check* only; the blocklist checks above remain the hard gate.
        return True
    return parser.can_fetch(_USER_AGENT, url)
