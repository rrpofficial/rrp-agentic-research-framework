"""Maintained base feed: StevenBlack's unified hosts list (malware/adware/
phishing aggregation). Downloaded once at install time and manually
re-refreshed thereafter -- not on every call, to avoid adding network latency
to every research request.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import requests

from research_agent.config import BASE_FEED_URL

_HOSTS_PREFIXES = ("0.0.0.0 ", "127.0.0.1 ")


def parse_hosts_content(raw: str) -> set[str]:
    domains: set[str] = set()
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for prefix in _HOSTS_PREFIXES:
            if line.startswith(prefix):
                rest = line[len(prefix):].strip()
                domain = rest.split()[0] if rest else ""
                if domain and domain not in ("localhost", "0.0.0.0"):
                    domains.add(domain.lower())
                break
    return domains


def refresh(blocklist_dir: Path, timeout: int = 30) -> int:
    """Download and atomically replace the base feed. Returns the domain count.

    Raises on network/parse failure -- the caller decides whether that's fatal
    (install.sh) or a logged-and-continue situation (checker.py at query time).
    """
    response = requests.get(BASE_FEED_URL, timeout=timeout)
    response.raise_for_status()
    domains = parse_hosts_content(response.text)
    if not domains:
        raise ValueError("base feed refresh produced zero domains; refusing to replace existing feed")

    blocklist_dir.mkdir(parents=True, exist_ok=True)
    feed_path = blocklist_dir / "base-feed.txt"
    tmp_path = feed_path.with_suffix(".txt.tmp")
    tmp_path.write_text("\n".join(sorted(domains)) + "\n", encoding="utf-8")
    tmp_path.replace(feed_path)

    meta = {
        "source_url": BASE_FEED_URL,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sha256": hashlib.sha256(response.content).hexdigest(),
        "line_count": len(domains),
    }
    (blocklist_dir / "base-feed.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return len(domains)


def load(blocklist_dir: Path) -> set[str]:
    feed_path = blocklist_dir / "base-feed.txt"
    if not feed_path.exists():
        return set()
    return {
        line.strip().lower()
        for line in feed_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def load_static_supplement(blocklist_dir: Path) -> set[str]:
    supplement_path = blocklist_dir / "static-supplement.txt"
    if not supplement_path.exists():
        return set()
    return {
        line.strip().lower()
        for line in supplement_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
