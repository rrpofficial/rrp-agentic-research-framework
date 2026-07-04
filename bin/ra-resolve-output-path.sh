#!/usr/bin/env bash
# Resolve and validate a user-supplied output directory. Pure bash, no
# container -- no untrusted content is touched here, only a path string.
#
# Usage: ra-resolve-output-path.sh <raw-path>
# On success: prints the resolved absolute path to stdout, exit 0.
# On rejection: prints a reason to stderr, exit 1. The calling agent must
# surface that message verbatim and re-prompt rather than retry silently.
set -euo pipefail

[[ $# -eq 1 ]] || { echo "usage: $0 <raw-path>" >&2; exit 1; }

raw_path="$1"

# Expand ~ and env vars.
expanded="${raw_path/#\~/$HOME}"
expanded="$(eval echo "$expanded")"

# Collapse .. / symlinks into a real absolute path. -m allows the final
# component to not exist yet (mkdir -p happens after validation).
resolved="$(realpath -m -- "$expanded")"

deny_roots=(/ /etc /usr /bin /sbin /boot /sys /proc /dev /root /var /lib /lib64)
for root in "${deny_roots[@]}"; do
  if [[ "$resolved" == "$root" || "$resolved" == "$root"/* ]]; then
    echo "refusing to write into '$resolved' -- it is or is inside a protected system path ($root)" >&2
    exit 1
  fi
done

mkdir -p "$resolved"
echo "$resolved"
