#!/usr/bin/env bash
# Build (or rebuild) the rrp-agentic-research-framework sandbox image from this install's
# own pyproject.toml/uv.lock/src -- run by install.sh, and manually re-runnable
# after pulling framework updates.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh

command -v docker >/dev/null 2>&1 || die "docker is required but not found on PATH"

info "Building $IMAGE_NAME from $RA_HOME ..."
docker build -t "$IMAGE_NAME" -f "$RA_HOME/docker/Dockerfile" "$RA_HOME"
info "Built $IMAGE_NAME"
