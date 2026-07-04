#!/usr/bin/env bash
# Usage: ra-convert-html.sh <local-html-path>
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh
require_docker

[[ $# -eq 1 ]] || die "usage: $0 <local-html-path>"
resolve_single_file_mount "$1"
run_container none convert-html "$CONTAINER_FILE_PATH"
