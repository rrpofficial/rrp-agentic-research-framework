#!/usr/bin/env bash
# Usage: ra-fetch-web.sh <url> [--confirm-typosquat]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh
require_docker
run_container bridge fetch-web "$@"
