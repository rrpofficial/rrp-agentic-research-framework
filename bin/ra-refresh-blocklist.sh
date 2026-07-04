#!/usr/bin/env bash
# Refresh the maintained base blocklist feed. Run at install time and
# manually re-runnable any time -- deliberately NOT run automatically before
# every research request, to avoid adding network latency to every call.
#
# Needs write access to data/blocklist, unlike every other wrapper script
# (which mounts it read-only), so this uses its own docker run rather than
# _lib.sh's run_container.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh
require_docker

mkdir -p "$RA_HOME/data/blocklist" "$RA_HOME/logs"

docker run --rm \
  --network bridge \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  --user 1000:1000 \
  --pids-limit 128 \
  --memory 1g --memory-swap 1g \
  --cpus 2 \
  -v "$RA_HOME/data/blocklist:/data/blocklist:rw" \
  -v "$RA_HOME/logs:/logs:rw" \
  "$IMAGE_NAME" refresh-blocklist
