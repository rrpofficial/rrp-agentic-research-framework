"""Central path/config resolution for the rrp-agentic-research-framework toolkit.

All paths are resolved relative to RA_HOME so the exact same code runs
identically whether invoked inside the sandboxed container (where RA_HOME is
fixed to /data, /output, /logs mount points) or, for local dev/testing,
directly on a host checkout.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_path(name: str, default: str) -> Path:
    return Path(os.environ.get(name, default)).expanduser()


@dataclass(frozen=True)
class Paths:
    blocklist_dir: Path
    output_dir: Path
    corpus_dir: Path | None
    logs_dir: Path


def load_paths() -> Paths:
    """Resolve runtime paths from environment variables set by the bin/ra-*.sh wrappers.

    Inside the container these map to the bind mounts: /data/blocklist (ro),
    /output (rw), /corpus (ro, optional), /logs (rw). Outside the container
    (local dev) they default to a `./data`, `./_scratch-output`, `./logs`
    layout under the current working directory.
    """
    corpus_env = os.environ.get("RA_CORPUS_DIR")
    return Paths(
        blocklist_dir=_env_path("RA_BLOCKLIST_DIR", "./data/blocklist"),
        output_dir=_env_path("RA_OUTPUT_DIR", "./_scratch-output"),
        corpus_dir=Path(corpus_env).expanduser() if corpus_env else None,
        logs_dir=_env_path("RA_LOGS_DIR", "./logs"),
    )


BASE_FEED_URL = "https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts"
