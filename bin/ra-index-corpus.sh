#!/usr/bin/env bash
# Usage: ra-index-corpus.sh <local-corpus-dir>
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh
require_docker

[[ $# -eq 1 ]] || die "usage: $0 <local-corpus-dir>"
host_dir="$(realpath -e -- "$1")" || die "directory not found: $1"
export RA_CORPUS_DIR_HOST="$host_dir"
index_key="$(stable_hash "$host_dir")"
run_container none index-corpus /corpus --index-key "$index_key"
