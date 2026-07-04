#!/usr/bin/env bash
# Reverses exactly what install.sh did, using the MANIFEST.txt it wrote.
# Refuses to run without a manifest -- it never guesses what to remove, and
# it never touches any research output/vault notes you've generated.
#
# Usage: uninstall.sh [--purge-all]
#   --purge-all   also delete data/blocklist/custom-blocklist.txt and
#                 logs/audit.jsonl (kept by default since they're
#                 user-authored/user-history content).
set -euo pipefail

PURGE_ALL=false
[[ "${1:-}" == "--purge-all" ]] && PURGE_ALL=true

RA_HOME_DEFAULT="$HOME/.local/share/rrp-agentic-research-framework"
MANIFEST="$RA_HOME_DEFAULT/MANIFEST.txt"

if [[ -t 2 ]]; then
  COLOR_RED=$'\033[0;31m'; COLOR_GREEN=$'\033[0;32m'; COLOR_RESET=$'\033[0m'
else
  COLOR_RED=''; COLOR_GREEN=''; COLOR_RESET=''
fi

die() { echo "${COLOR_RED}error: $*${COLOR_RESET}" >&2; exit 1; }
warn() { echo "${COLOR_RED}warning: $*${COLOR_RESET}" >&2; }
info() { echo "${COLOR_GREEN}==> $*${COLOR_RESET}" >&2; }
ok() { echo "${COLOR_GREEN}$*${COLOR_RESET}"; }

[[ -f "$MANIFEST" ]] || die "no MANIFEST.txt found at $MANIFEST -- nothing known to uninstall (or install.sh never completed). Refusing to guess."

declare -A fields
perms=()
while IFS= read -r line || [[ -n "$line" ]]; do
  [[ -z "$line" ]] && continue
  key="${line%%=*}"
  val="${line#*=}"
  if [[ "$key" == "PERM" ]]; then
    perms+=("$val")
  else
    fields["$key"]="$val"
  fi
done < "$MANIFEST"

RA_HOME="${fields[RA_HOME]:-$RA_HOME_DEFAULT}"
SKILLS_DIR="${fields[SKILLS_DIR]:-}"
SETTINGS_FILE="${fields[SETTINGS_FILE]:-}"
IMAGE="${fields[IMAGE]:-rrp-agentic-research-framework:latest}"

# Invariant: never operate outside a path we're certain we own.
case "$RA_HOME" in
  "$HOME"/.local/share/rrp-agentic-research-framework) : ;;
  *) die "RA_HOME in manifest ('$RA_HOME') does not resolve under \$HOME/.local/share -- refusing to touch it." ;;
esac

# ------------------------------------------------------------ Remove plugin
if [[ -n "$SKILLS_DIR" && -d "$SKILLS_DIR" ]]; then
  info "Removing plugin at $SKILLS_DIR"
  rm -rf -- "$SKILLS_DIR"
fi

# --------------------------------------------------------- Revert settings.json
if [[ -n "$SETTINGS_FILE" && -f "$SETTINGS_FILE" && ${#perms[@]} -gt 0 ]]; then
  info "Removing ${#perms[@]} permission entr$([[ ${#perms[@]} -eq 1 ]] && echo y || echo ies) from $SETTINGS_FILE"
  python3 - "$SETTINGS_FILE" "${perms[@]}" <<'PYEOF'
import json
import sys
from pathlib import Path

settings_path = Path(sys.argv[1])
to_remove = set(sys.argv[2:])

settings = json.loads(settings_path.read_text())
allow = settings.get("permissions", {}).get("allow", [])
remaining = [p for p in allow if p not in to_remove]

if remaining == allow:
    sys.exit(0)

if remaining:
    settings["permissions"]["allow"] = remaining
else:
    # Leave no empty-shell residue: drop "allow" if it's now empty, and
    # drop "permissions" entirely if that was its only key -- a genuine
    # revert to the pristine pre-install file, not just a functional no-op.
    settings["permissions"].pop("allow", None)
    if not settings["permissions"]:
        settings.pop("permissions", None)

settings_path.write_text(json.dumps(settings, indent=2) + "\n")
PYEOF
fi

# ------------------------------------------------------------- Remove docker image
if docker image inspect "$IMAGE" >/dev/null 2>&1; then
  info "Removing docker image $IMAGE"
  docker rmi "$IMAGE" >/dev/null 2>&1 || warn "could not remove image $IMAGE (containers still using it?)"
fi

# ------------------------------------------------------------- Remove RA_HOME
if [[ -d "$RA_HOME" ]]; then
  if $PURGE_ALL; then
    info "Removing $RA_HOME entirely (--purge-all)"
    rm -rf -- "$RA_HOME"
  else
    info "Removing $RA_HOME (keeping custom-blocklist.txt and logs/audit.jsonl -- pass --purge-all to remove those too)"
    keep_custom="$RA_HOME/data/blocklist/custom-blocklist.txt"
    keep_audit="$RA_HOME/logs/audit.jsonl"
    tmp_keep_dir="$(mktemp -d)"
    [[ -f "$keep_custom" ]] && cp "$keep_custom" "$tmp_keep_dir/custom-blocklist.txt"
    [[ -f "$keep_audit" ]] && cp "$keep_audit" "$tmp_keep_dir/audit.jsonl"

    rm -rf -- "$RA_HOME"

    if [[ -f "$tmp_keep_dir/custom-blocklist.txt" || -f "$tmp_keep_dir/audit.jsonl" ]]; then
      mkdir -p "$RA_HOME/data/blocklist" "$RA_HOME/logs"
      [[ -f "$tmp_keep_dir/custom-blocklist.txt" ]] && mv "$tmp_keep_dir/custom-blocklist.txt" "$keep_custom"
      [[ -f "$tmp_keep_dir/audit.jsonl" ]] && mv "$tmp_keep_dir/audit.jsonl" "$keep_audit"
      echo "Kept: $keep_custom"
      echo "Kept: $keep_audit"
    fi
    rm -rf "$tmp_keep_dir"
  fi
fi

echo
ok "Uninstalled. Nothing under any research output directory (vault or"
ok "otherwise) was touched -- only the plugin, its runtime, and the"
ok "permission entries install.sh added."
