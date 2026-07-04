#!/usr/bin/env bash
# Usage: ra-convert-epub.sh <local-epub-path>
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh
require_docker

[[ $# -eq 1 ]] || die "usage: $0 <local-epub-path>"
resolve_single_file_mount "$1"
run_container none convert-epub "$CONTAINER_FILE_PATH"
