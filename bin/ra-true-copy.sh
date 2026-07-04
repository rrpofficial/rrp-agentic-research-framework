#!/usr/bin/env bash
# Usage: ra-true-copy.sh <url-or-local-path> [--output-dir <dir>] [other CLI flags...]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./_lib.sh
require_docker

[[ $# -ge 1 ]] || die "usage: $0 <url-or-local-path> [--output-dir <dir>] [flags...]"
source_arg="$1"; shift

output_dir="$HOME"
remaining_args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --output-dir)
      output_dir="$2"; shift 2 ;;
    *)
      remaining_args+=("$1"); shift ;;
  esac
done

resolved_output="$("$RA_HOME/bin/ra-resolve-output-path.sh" "$output_dir")"
export RA_OUTPUT_DIR="$resolved_output"

if [[ "$source_arg" == http://* || "$source_arg" == https://* ]]; then
  result="$(run_container bridge true-copy "$source_arg" --output-dir /output "${remaining_args[@]}")"
else
  resolve_single_file_mount "$source_arg"
  result="$(run_container none true-copy "$CONTAINER_FILE_PATH" --output-dir /output "${remaining_args[@]}")"
fi

# The CLI only knows the container-internal /output path -- translate it
# back to the real host path so whoever reads this JSON (agent or human)
# gets something they can actually open.
echo "${result//\/output\//$resolved_output/}"
