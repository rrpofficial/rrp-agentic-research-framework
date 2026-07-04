#!/usr/bin/env bash
# Installs the rrp-agentic-research-framework Claude Code plugin + its sandboxed support
# runtime. Idempotent: safe to re-run (e.g. after `git pull`).
#
# What it does:
#   1. Preflight-checks docker/uv (never auto-installs them).
#   2. Copies the support runtime (docker/, src/, bin/, pyproject.toml,
#      uv.lock, data/blocklist/) to ~/.local/share/rrp-agentic-research-framework.
#   3. `uv lock` + docker build the sandbox image.
#   4. Creates data/blocklist/custom-blocklist.txt from a template, only if
#      it doesn't already exist (never overwrites user edits on reinstall).
#   5. Refreshes the maintained base blocklist feed (warns, doesn't fail
#      install, if offline).
#   6. Copies .claude-plugin/, agents/, commands/ to
#      ~/.claude/skills/rrp-agentic-research-framework/ (auto-loads as rrp-agentic-research-framework@skills-dir).
#   7. Additively patches ~/.claude/settings.json's permissions.allow (backs
#      up the original first; never touches any other existing key).
#   8. Writes ~/.local/share/rrp-agentic-research-framework/MANIFEST.txt so uninstall.sh can
#      reverse every one of the above precisely.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RA_HOME="$HOME/.local/share/rrp-agentic-research-framework"
SKILLS_DIR="$HOME/.claude/skills/rrp-agentic-research-framework"
SETTINGS_FILE="$HOME/.claude/settings.json"
MANIFEST="$RA_HOME/MANIFEST.txt"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"

if [[ -t 2 ]]; then
  COLOR_RED=$'\033[0;31m'; COLOR_GREEN=$'\033[0;32m'; COLOR_RESET=$'\033[0m'
else
  COLOR_RED=''; COLOR_GREEN=''; COLOR_RESET=''
fi

die() { echo "${COLOR_RED}error: $*${COLOR_RESET}" >&2; exit 1; }
warn() { echo "${COLOR_RED}warning: $*${COLOR_RESET}" >&2; }
info() { echo "${COLOR_GREEN}==> $*${COLOR_RESET}" >&2; }
ok() { echo "${COLOR_GREEN}$*${COLOR_RESET}"; }

# ---------------------------------------------------------------- Preflight
command -v docker >/dev/null 2>&1 || die "docker is required. Install it, then re-run this script."
docker info >/dev/null 2>&1 || die "docker is installed but not usable (daemon not running / permission denied). Fix that, then re-run."
command -v uv >/dev/null 2>&1 || die "uv is required (https://docs.astral.sh/uv/). Install it, then re-run this script."

# ------------------------------------------------------------- Reinstall guard
# Capture any PERM= entries this framework already owns from a prior install
# BEFORE anything below touches settings.json. On a reinstall, the
# permissions we added last time are already present in settings.json, so
# recomputing "newly added" from scratch would (incorrectly) come up empty
# and this run's manifest would forget we own them -- a later uninstall.sh
# would then leave them stranded forever. Carrying prior ownership forward
# and union-ing it with anything newly added this run fixes that.
PRIOR_PERMS_FILE="$(mktemp)"
if [[ -f "$MANIFEST" ]]; then
  info "Existing install detected -- backing up its manifest before continuing."
  cp "$MANIFEST" "$MANIFEST.bak.$TIMESTAMP"
  grep '^PERM=' "$MANIFEST" | sed 's/^PERM=//' > "$PRIOR_PERMS_FILE" || true
fi

# --------------------------------------------------------------- Copy runtime
info "Copying support runtime to $RA_HOME"
mkdir -p "$RA_HOME"
for item in docker src bin pyproject.toml uv.lock .python-version; do
  rm -rf "${RA_HOME:?}/$item"
  cp -R "$REPO_DIR/$item" "$RA_HOME/$item"
done
mkdir -p "$RA_HOME/data/blocklist" "$RA_HOME/logs"
# Static supplement is framework-maintained -- always sync from the repo.
cp "$REPO_DIR/data/blocklist/static-supplement.txt" "$RA_HOME/data/blocklist/static-supplement.txt"
chmod +x "$RA_HOME"/bin/*.sh

# ------------------------------------------------------- Custom blocklist init
if [[ ! -f "$RA_HOME/data/blocklist/custom-blocklist.txt" ]]; then
  info "Creating an empty custom-blocklist.txt (yours to edit any time -- never overwritten by reinstall/update)"
  cat > "$RA_HOME/data/blocklist/custom-blocklist.txt" <<'EOF'
# rrp-agentic-research-framework custom blocklist
#
# One domain or pattern per line. Add a domain here any time you personally
# spot something fishy -- it takes effect on the very next request, no
# reinstall or restart needed. A bare domain blocks it and all subdomains.
# Prefix a line with `re:` to use a regex against the full hostname instead.
#
# Examples:
#   evil-phishing-site.example
#   re:.*\.suspicious-tld$
EOF
fi

# ------------------------------------------------------------------- uv lock
info "Resolving Python dependencies (uv lock)"
(cd "$RA_HOME" && uv lock)

# ---------------------------------------------------------------- Docker build
info "Building sandbox image (this can take a few minutes the first time)"
"$RA_HOME/bin/ra-build-image.sh"

# ------------------------------------------------------------- Blocklist refresh
info "Refreshing base safety blocklist feed"
if ! "$RA_HOME/bin/ra-refresh-blocklist.sh"; then
  warn "base blocklist refresh failed (offline?) -- continuing install."
  warn "         Safety checks will rely on the custom list + structural heuristics"
  warn "         until you re-run: $RA_HOME/bin/ra-refresh-blocklist.sh"
fi

# --------------------------------------------------------- Plugin activation
info "Activating plugin at $SKILLS_DIR"
rm -rf "$SKILLS_DIR"
mkdir -p "$SKILLS_DIR"
cp -R "$REPO_DIR/.claude-plugin" "$SKILLS_DIR/.claude-plugin"
cp -R "$REPO_DIR/agents" "$SKILLS_DIR/agents"
cp -R "$REPO_DIR/commands" "$SKILLS_DIR/commands"

# ------------------------------------------------------- settings.json patch
info "Patching $SETTINGS_FILE permissions (additive, backed up first)"
mkdir -p "$(dirname "$SETTINGS_FILE")"
[[ -f "$SETTINGS_FILE" ]] && cp "$SETTINGS_FILE" "$SETTINGS_FILE.bak.$TIMESTAMP"

# Plain python3 (no rrp-agentic-research-framework deps needed for this stdlib-only JSON
# merge, so this intentionally does not go through uv) -- additive only,
# never touches any other existing key in settings.json.
ADDED_PERMS_FILE="$(mktemp)"
python3 - "$SETTINGS_FILE" "$ADDED_PERMS_FILE" "$PRIOR_PERMS_FILE" <<'PYEOF'
import json
import sys
from pathlib import Path

settings_path = Path(sys.argv[1])
added_perms_path = Path(sys.argv[2])
prior_perms_path = Path(sys.argv[3])

settings = json.loads(settings_path.read_text()) if settings_path.exists() else {}
settings.setdefault("permissions", {}).setdefault("allow", [])

new_perms = [
    "WebSearch",
    "WebFetch",
    "Bash(~/.local/share/rrp-agentic-research-framework/bin/*)",
]
newly_added = [p for p in new_perms if p not in settings["permissions"]["allow"]]
settings["permissions"]["allow"].extend(newly_added)

# Manifest should list every permission this framework owns, not just the
# ones newly inserted THIS run -- union with whatever a prior install
# already recorded as owned, so reinstalling never loses that provenance.
prior_owned = [
    line.strip() for line in prior_perms_path.read_text().splitlines() if line.strip()
] if prior_perms_path.exists() else []
owned = list(dict.fromkeys(prior_owned + newly_added))  # de-duplicate, preserve order

settings_path.write_text(json.dumps(settings, indent=2) + "\n")
added_perms_path.write_text("".join(p + "\n" for p in owned))
PYEOF
rm -f "$PRIOR_PERMS_FILE"

# -------------------------------------------------------------------- Manifest
{
  echo "SKILLS_DIR=$SKILLS_DIR"
  echo "RA_HOME=$RA_HOME"
  echo "SETTINGS_FILE=$SETTINGS_FILE"
  echo "SETTINGS_BACKUP=$SETTINGS_FILE.bak.$TIMESTAMP"
  echo "IMAGE=rrp-agentic-research-framework:latest"
  # `|| [[ -n "$perm" ]]` guards against a final line with no trailing
  # newline being silently dropped by `read` (it would otherwise return
  # non-zero on that last read and the loop body would never run for it).
  while IFS= read -r perm || [[ -n "$perm" ]]; do
    [[ -n "$perm" ]] && echo "PERM=$perm"
  done < "$ADDED_PERMS_FILE"
} > "$MANIFEST"
rm -f "$ADDED_PERMS_FILE"

echo
ok "Installed. Restart Claude Code (or start a new session) so the"
ok "rrp-agentic-research-framework@skills-dir plugin loads, then try:"
echo
echo "    /research \"some topic you care about\""
echo
echo "Custom blocklist you can edit any time:"
echo "    $RA_HOME/data/blocklist/custom-blocklist.txt"
echo
echo "To expose these tools to other MCP-compatible agent frameworks, point"
echo "their MCP client at:"
echo "    uv run --project $RA_HOME rrp-agentic-research-framework-mcp"
