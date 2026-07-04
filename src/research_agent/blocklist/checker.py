"""The safety-gate enforcement point. Every fetch path (web_fetcher.py,
convert/true_copy.py) MUST call check() before issuing any outbound request,
and again on the final URL after following redirects. This is the actual
backstop -- LLM-level caution in the web-researcher agent's own instructions
is a supplementary first line of defense only; a prompt-injected or careless
agent cannot bypass this because it runs in plain application code.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from research_agent.blocklist import base_feed, custom, heuristics


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    requires_confirmation: bool
    tier: str
    reason: str


def _hostname(url: str) -> str:
    parsed = urlparse(url)
    hostname = parsed.hostname or parsed.path.split("/")[0]
    if not hostname:
        raise ValueError(f"could not determine hostname from url: {url!r}")
    return hostname.lower()


def check(url: str, blocklist_dir: Path) -> Verdict:
    hostname = _hostname(url)

    if heuristics.is_onion(hostname):
        return Verdict(False, False, "onion", f"{hostname} is a .onion host; always denied")

    custom_hit = custom.matches(hostname, blocklist_dir)
    if custom_hit:
        return Verdict(False, False, "custom", f"{hostname} matches your custom blocklist entry '{custom_hit}'")

    base_domains = base_feed.load(blocklist_dir)
    supplement_domains = base_feed.load_static_supplement(blocklist_dir)
    if not base_domains and not supplement_domains:
        # Base feed unavailable (e.g. never refreshed, or offline install).
        # We do not fail open silently -- surface this in the reason string
        # so callers can log/warn, but we still allow the deny-list checks
        # already run above (onion, custom) to stand; only the maintained
        # feed's protection is degraded.
        combined_note = " (warning: base safety feed is empty/unrefreshed -- relying on custom list + heuristics only)"
    else:
        combined_note = ""

    all_feed_domains = base_domains | supplement_domains
    hit = custom.domain_or_subdomain_match(hostname, all_feed_domains)
    if hit:
        source = "static-supplement" if hit in supplement_domains else "base-feed"
        return Verdict(False, False, source, f"{hostname} matches the {source} malware/phishing/piracy list entry '{hit}'")

    typosquat_target = heuristics.typosquat_match(hostname)
    if typosquat_target:
        return Verdict(
            False,
            True,
            "typosquat",
            f"{hostname} looks like a possible typosquat of '{typosquat_target}' -- confirm before proceeding" + combined_note,
        )

    return Verdict(True, False, "ok", f"{hostname} passed all safety checks" + combined_note)
