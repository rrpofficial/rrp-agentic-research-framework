"""Append-only audit trail: every fetch attempt and its blocklist verdict,
for traceability and compliance with the "avoid suspicious/illegal sites"
mandate. One JSON object per line, never rewritten or truncated.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


def log_event(logs_dir: Path, event: str, **fields: Any) -> None:
    logs_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "event": event,
        **fields,
    }
    with (logs_dir / "audit.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
