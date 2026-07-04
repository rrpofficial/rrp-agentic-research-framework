"""Paywall detection heuristic for the true-copy codepath. Deliberately
conservative: genuine uncertainty is reported as "ambiguous", never silently
resolved to "clear" -- ambiguous cases must be confirmed by a human, not
guessed by any automated logic (LLM or otherwise).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

from bs4 import BeautifulSoup

Verdict = Literal["clear", "paywalled", "ambiguous"]

_KNOWN_PAYWALLED_DOMAINS = {
    "nytimes.com", "wsj.com", "ft.com", "economist.com", "washingtonpost.com",
    "bloomberg.com", "newyorker.com", "theathletic.com", "medium.com",
}

_PAYWALL_MARKERS = re.compile(
    r"paywall|metered-content|subscriber-only|piano-inline|"
    r"regwall|subscription-required|premium-content",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class PaywallCheck:
    verdict: Verdict
    reason: str


def _markup_marker_hit(html_text: str) -> str | None:
    """Search only structural markup (class/id attributes, <meta> tags) for
    paywall markers -- never the page's own visible prose, which could
    legitimately discuss "paywalls" as a topic without being paywalled itself.
    """
    soup = BeautifulSoup(html_text, "lxml")

    for tag in soup.find_all(True):
        for attr in ("class", "id"):
            value = tag.get(attr)
            if not value:
                continue
            joined = " ".join(value) if isinstance(value, list) else str(value)
            if _PAYWALL_MARKERS.search(joined):
                return f"element <{tag.name} {attr}=\"{joined}\">"

    for meta in soup.find_all("meta"):
        name = str(meta.get("name") or meta.get("property") or "")
        content = str(meta.get("content") or "")
        if _PAYWALL_MARKERS.search(name) or _PAYWALL_MARKERS.search(content):
            return f"<meta name=\"{name}\" content=\"{content}\">"

    return None


def check(url: str, html_text: str) -> PaywallCheck:
    hostname = (urlparse(url).hostname or "").lower().removeprefix("www.")
    if hostname in _KNOWN_PAYWALLED_DOMAINS:
        return PaywallCheck("paywalled", f"{hostname} is a known paywalled domain")

    marker_hit = _markup_marker_hit(html_text)
    if marker_hit:
        return PaywallCheck("paywalled", f"page markup contains a known paywall marker in {marker_hit}")

    # Text-to-markup ratio: a page that's almost all markup and very little
    # visible text past some minimal boilerplate is a common truncated/teaser
    # paywall pattern -- but this signal alone is noisy, so it only produces
    # "ambiguous", never an outright "paywalled" denial.
    visible_chars = len(re.sub(r"<[^>]+>", "", html_text))
    total_chars = max(len(html_text), 1)
    ratio = visible_chars / total_chars
    if ratio < 0.05 and total_chars > 2000:
        return PaywallCheck(
            "ambiguous",
            f"unusually low text-to-markup ratio ({ratio:.1%}) -- may be a teaser/paywalled page, confirm before proceeding",
        )

    return PaywallCheck("clear", "no paywall markers detected")
