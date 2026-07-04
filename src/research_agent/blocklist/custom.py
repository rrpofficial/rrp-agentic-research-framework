"""User-editable custom blocklist.

Read fresh from disk on every single check call -- never cached in-process --
so that a user editing this file with any text editor takes effect on the
very next research run, with no rebuild or restart of anything. This is a
plain UTF-8 text file: one domain/pattern per line, `#` starts a comment,
blank lines ignored, and an optional `re:<pattern>` prefix allows a regex
escape hatch for pattern-based blocking (e.g. `re:.*\\.example\\.net$`).
"""

from __future__ import annotations

import re
from pathlib import Path

TEMPLATE = """\
# rrp-agentic-research-framework custom blocklist
#
# One domain or pattern per line. Add a domain here any time you personally
# spot something fishy -- it takes effect on the very next request, no
# reinstall or restart needed. A bare domain blocks it and all subdomains.
# Prefix a line with `re:` to use a regex against the full hostname instead.
#
# Examples:
#   evil-phishing-site.example
#   re:.*\\.suspicious-tld$
"""


def load_entries(blocklist_dir: Path) -> tuple[set[str], list[re.Pattern[str]]]:
    path = blocklist_dir / "custom-blocklist.txt"
    domains: set[str] = set()
    patterns: list[re.Pattern[str]] = []
    if not path.exists():
        return domains, patterns

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("re:"):
            patterns.append(re.compile(line[len("re:"):]))
        else:
            domains.add(line.lower())
    return domains, patterns


def domain_or_subdomain_match(hostname: str, domains: set[str]) -> str | None:
    hostname = hostname.lower()
    labels = hostname.split(".")
    for i in range(len(labels)):
        candidate = ".".join(labels[i:])
        if candidate in domains:
            return candidate
    return None


def matches(hostname: str, blocklist_dir: Path) -> str | None:
    """Return the matched entry (domain or pattern) if hostname is on the
    custom list, else None. Domain match takes precedence for a clearer
    error message; falls back to regex patterns.
    """
    domains, patterns = load_entries(blocklist_dir)
    hit = domain_or_subdomain_match(hostname, domains)
    if hit:
        return hit
    for pattern in patterns:
        if pattern.search(hostname):
            return f"re:{pattern.pattern}"
    return None


def ensure_template(blocklist_dir: Path) -> None:
    """Create custom-blocklist.txt from the template only if it doesn't
    already exist -- install.sh calls this, and it must never overwrite
    user-authored content on a reinstall.
    """
    path = blocklist_dir / "custom-blocklist.txt"
    if not path.exists():
        blocklist_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(TEMPLATE, encoding="utf-8")
