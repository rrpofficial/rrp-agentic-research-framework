"""Structural safety heuristics that need no external list: .onion hosts and
typosquat detection against a small set of high-value domains.
"""

from __future__ import annotations

import tldextract

# Use only the snapshot bundled with the tldextract package -- never fetch a
# live public-suffix-list update and never write a cache. This runs inside a
# --read-only, --network none (for most subcommands) container, so both the
# default network fetch and the default on-disk cache would fail loudly (and
# uselessly retry) on every single call otherwise.
_extract = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)

# High-value domains worth protecting against typosquatting/homoglyph tricks.
# Deliberately small and curated -- this is a soft-block heuristic (requires
# human confirmation), not a hard deny, so false positives must stay rare.
_PROTECTED_DOMAINS = [
    "google.com", "github.com", "wikipedia.org", "arxiv.org", "gutenberg.org",
    "sec.gov", "irs.gov", "who.int", "un.org", "microsoft.com", "apple.com",
    "amazon.com", "paypal.com", "wellsfargo.com", "chase.com", "bankofamerica.com",
]


def is_onion(hostname: str) -> bool:
    return hostname.lower().endswith(".onion")


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i] + [0] * len(b)
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def typosquat_match(hostname: str) -> str | None:
    """Return the protected domain `hostname` looks like a near-miss of, if any.

    A near-miss is edit distance 1-2 against the registrable domain (not the
    full hostname, so legitimate subdomains like docs.github.com don't trip
    this), and never an exact match (exact matches are legitimate).
    """
    ext = _extract(hostname)
    registrable = f"{ext.domain}.{ext.suffix}".lower()
    for protected in _PROTECTED_DOMAINS:
        if registrable == protected:
            return None
        distance = _levenshtein(registrable, protected)
        if 0 < distance <= 2:
            return protected
    return None
