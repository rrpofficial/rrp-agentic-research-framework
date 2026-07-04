#!/usr/bin/env bash
# Shared helpers for the ra-*.sh wrapper scripts. Source this, don't execute it.
set -euo pipefail

# RA_HOME is the directory containing this bin/ folder -- works whether
# invoked from a plain repo checkout (dev/testing via .mcp.json) or from the
# copy install.sh places at ~/.local/share/rrp-agentic-research-framework.
RA_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export RA_HOME

IMAGE_NAME="rrp-agentic-research-framework:latest"

if [[ -t 2 ]]; then
  COLOR_RED=$'\033[0;31m'; COLOR_GREEN=$'\033[0;32m'; COLOR_RESET=$'\033[0m'
else
  COLOR_RED=''; COLOR_GREEN=''; COLOR_RESET=''
fi

die() {
  echo "${COLOR_RED}error: $*${COLOR_RESET}" >&2
  exit 1
}

info() {
  echo "${COLOR_GREEN}$*${COLOR_RESET}" >&2
}

require_docker() {
  command -v docker >/dev/null 2>&1 || die "docker is required but not found on PATH"
  docker image inspect "$IMAGE_NAME" >/dev/null 2>&1 \
    || die "docker image '$IMAGE_NAME' not found -- run install.sh (or bin/ra-build-image.sh) first"
}

# stable_hash <string> -> first 16 hex chars of sha256(string)
stable_hash() {
  printf '%s' "$1" | sha256sum | cut -c1-16
}

# resolve_single_file_mount <host-path>
# Validates the file exists, sets RA_CORPUS_DIR_HOST (its parent directory,
# mounted read-only as /corpus by run_container) and CONTAINER_FILE_PATH
# (the resulting /corpus/<basename> to pass to the CLI) as plain variables
# in the CALLER's shell.
#
# Must be called as a plain statement (`resolve_single_file_mount "$x"`),
# NEVER via command substitution (`x="$(resolve_single_file_mount ...)"`) --
# command substitution forks a subshell, and an `export` inside that subshell
# never reaches the parent shell where run_container actually runs. That
# exact mistake is why this comment is here: it silently produced an empty
# RA_CORPUS_DIR_HOST and a "no such file" error inside the container.
resolve_single_file_mount() {
  local host_path
  host_path="$(realpath -e -- "$1")" || die "file not found: $1"
  RA_CORPUS_DIR_HOST="$(dirname "$host_path")"
  export RA_CORPUS_DIR_HOST
  CONTAINER_FILE_PATH="/corpus/$(basename "$host_path")"
}

# run_container <network_mode> <cli_args...>
# Reads the optional env vars RA_OUTPUT_DIR and RA_CORPUS_DIR_HOST (already
# resolved/validated by the calling wrapper script) to decide which bind
# mounts to add. RA_HOME/data/blocklist and RA_HOME/logs are always mounted.
run_container() {
  local network_mode="$1"; shift
  mkdir -p "$RA_HOME/logs"

  local mounts=(
    -v "$RA_HOME/data/blocklist:/data/blocklist:ro"
    -v "$RA_HOME/logs:/logs:rw"
  )
  if [[ -n "${RA_OUTPUT_DIR:-}" ]]; then
    mkdir -p "$RA_OUTPUT_DIR"
    mounts+=(-v "$RA_OUTPUT_DIR:/output:rw")
  fi
  if [[ -n "${RA_CORPUS_DIR_HOST:-}" ]]; then
    mounts+=(-v "$RA_CORPUS_DIR_HOST:/corpus:ro")
  fi

  docker run --rm \
    --network "$network_mode" \
    --cap-drop=ALL \
    --security-opt no-new-privileges \
    --read-only \
    --tmpfs /tmp:rw,noexec,nosuid,size=256m \
    --user 1000:1000 \
    --pids-limit 128 \
    --memory 1g --memory-swap 1g \
    --cpus 2 \
    "${mounts[@]}" \
    "$IMAGE_NAME" "$@"
}
