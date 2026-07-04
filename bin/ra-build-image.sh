#!/usr/bin/env bash
# Build (or rebuild) the research-agent sandbox image from this install's
# own pyproject.toml/uv.lock/src -- run by install.sh, and manually re-runnable
# after pulling framework updates.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh

command -v docker >/dev/null 2>&1 || die "docker is required but not found on PATH"

echo "Building $IMAGE_NAME from $RA_HOME ..." >&2
docker build -t "$IMAGE_NAME" -f "$RA_HOME/docker/Dockerfile" "$RA_HOME"
echo "Built $IMAGE_NAME" >&2
