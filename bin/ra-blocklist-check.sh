#!/usr/bin/env bash
# Usage: ra-blocklist-check.sh <url>
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh
require_docker
run_container none check-blocklist "$@"
