# claude-research-agent

A Claude Code multi-agent research framework. Give it a topic; it researches
the public web and (optionally) a local document corpus (PDF/EPUB/Markdown/
text/HTML) in parallel, and writes Obsidian-ready markdown notes. It also
has a strict **true-copy** mode that reproduces one public source verbatim
via a deterministic, non-LLM conversion pipeline with a mandatory
word-for-word fidelity check.

All content extraction (web fetches, PDF/EPUB/HTML parsing) runs inside a
locked-down Docker sandbox -- non-root, read-only root filesystem, dropped
capabilities, no unbounded network -- so nothing it downloads or parses can
touch the host beyond the specific output directory you point it at. Every
fetch is checked against a safety blocklist (a maintained malware/phishing
feed + a small curated piracy list + your own live-editable custom list)
before it happens.

## Requirements

- [Docker](https://docs.docker.com/get-docker/) (daemon running, usable without needing `sudo` for your user)
- [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Claude Code

## Install

```bash
git clone <this-repo-url> claude-research-agent
cd claude-research-agent
./install.sh
```

This builds the sandbox image, refreshes the safety blocklist, and activates
the plugin at `~/.claude/skills/research-agent/` (auto-loads as
`research-agent@skills-dir` on your next Claude Code session). It also
additively patches `~/.claude/settings.json` so `/research` doesn't nag you
for permission on every web fetch or Bash call -- only three narrowly-scoped
entries are added (`WebSearch`, `WebFetch`, and `Bash` restricted to this
framework's own wrapper scripts), and the original file is backed up first.

Re-running `install.sh` any time (e.g. after `git pull`) is safe -- it never
overwrites your `data/blocklist/custom-blocklist.txt`.

## Use

```
/research "history of the CAP theorem"
/research "topic" --corpus ~/Documents/my-papers
/research "topic" --output ~/work/notes/obsidian-vaults/SoftwareEngineeringResources
/research --true-copy https://www.gutenberg.org/cache/epub/1342/pg1342.txt
```

`/research` always asks where to save output unless you pass `--output` --
press Enter to default to your home directory. Nothing is hardcoded to a
specific vault; point it at any folder, Obsidian vault or not.

## Adding to your own blocklist

Edit this file any time you personally spot something fishy -- it takes
effect on the very next request, no reinstall or restart needed:

```
~/.local/share/research-agent/data/blocklist/custom-blocklist.txt
```

One domain per line (blocks it and all subdomains), or `re:<pattern>` for a
regex against the hostname.

## Using it from another agent framework (not just this Claude Code plugin)

The deterministic tool layer -- blocklist checks, web fetch, PDF/EPUB/HTML
conversion, true-copy, corpus search -- is also exposed as an MCP server, so
any MCP-compatible framework can call it directly, independent of Claude
Code's plugin/subagent system:

```bash
uv run --project ~/.local/share/research-agent research-agent-mcp
```

Point any MCP client (Claude Desktop, another Claude Code instance,
LangChain/AutoGen with MCP support, etc.) at that stdio command.

## Uninstall

```bash
./uninstall.sh            # removes the plugin, sandbox image, and support
                           # runtime; keeps your custom blocklist + audit log
./uninstall.sh --purge-all  # also removes those
```

Reverses exactly what `install.sh` added to `~/.claude/settings.json` --
never touches any other setting, and never touches any research notes
you've already generated in whatever output directory you pointed it at.

## Architecture

- `agents/web-researcher.md`, `agents/offline-researcher.md`,
  `agents/true-copy-extractor.md` -- Claude Code subagents (the LLM-reasoning
  layer: search, synthesize, cite -- never used for the true-copy conversion
  itself).
- `commands/research.md` -- the `/research` orchestrator: resolves the
  output location, dispatches the two research subagents in parallel,
  synthesizes their notes.
- `src/research_agent/` -- the deterministic Python toolkit (blocklist
  checker, web fetcher, PDF/EPUB/HTML converters, fidelity checker,
  frontmatter writer, corpus search index, CLI, MCP server).
- `docker/Dockerfile` + `bin/ra-*.sh` -- the sandbox: every wrapper script
  runs the CLI inside a `--read-only`, `--cap-drop=ALL`,
  `--security-opt no-new-privileges` container with only the bind mounts it
  actually needs.
- `data/blocklist/static-supplement.txt` -- framework-maintained piracy list;
  `data/blocklist/custom-blocklist.txt` -- yours, created empty on install.

See `.claude-plugin/plugin.json` for the plugin manifest.
