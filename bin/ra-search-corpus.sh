#!/usr/bin/env bash
# Usage: ra-search-corpus.sh <local-corpus-dir> <query> [--limit N]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh
require_docker

[[ $# -ge 2 ]] || die "usage: $0 <local-corpus-dir> <query> [--limit N]"
corpus_dir="$1"; query="$2"; shift 2

host_dir="$(realpath -e -- "$corpus_dir")" || die "directory not found: $corpus_dir"
export RA_CORPUS_DIR_HOST="$host_dir"
index_key="$(stable_hash "$host_dir")"
run_container none search-corpus /corpus "$query" --index-key "$index_key" "$@"
