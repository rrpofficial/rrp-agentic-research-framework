---
name: research
description: Run a multi-agent research workflow on a topic -- dispatches web-researcher and offline-researcher in parallel, synthesizes an Obsidian-ready summary, enforces a strict safety blocklist, and writes only to a location you confirm.
user-invocable: true
allowed-tools:
  - Agent
  - Read
  - Write
  - Glob
  - Grep
  - Bash(~/.local/share/rrp-agentic-research-framework/bin/*)
---

# /research -- multi-agent research workflow

**Arguments:** `$ARGUMENTS`

Recognize these shapes in `$ARGUMENTS`:
- `<topic>` -- plain research request
- `<topic> --corpus <path>` -- also search a local document corpus
- `<topic> --output <path>` -- pre-supply the output location (skips the prompt below)
- `--true-copy <url-or-path> [--output <path>]` -- verbatim copy mode, skips straight to step 5

## Step 1 -- True-copy short-circuit

If `--true-copy` is present: resolve the output location (Step 2), then
dispatch **only** the `true-copy-extractor` agent with the source and
resolved output dir. Report its result and stop -- do not run the rest of
this workflow.

## Step 2 -- Resolve output location

If `--output <path>` was not given, ask in chat:

> Where should this research be saved? [Enter for ~/ (home directory)]

On a blank answer, use `$HOME`. Otherwise take whatever path they gave you
(this can be any Obsidian vault or any other folder -- nothing is hardcoded).

Resolve and validate it:
```
~/.local/share/rrp-agentic-research-framework/bin/ra-resolve-output-path.sh "<answer>"
```
- On rejection (prints a reason to stderr, e.g. a protected system path):
  show the reason verbatim and ask again.
- On success it prints the final absolute path -- this is `output_dir` for
  every subsequent step.
- If the resolved path is **not** under `$HOME`, explicitly confirm with the
  user ("this is outside your home directory, confirm you want to write
  there") before proceeding.

## Step 3 -- Optional local corpus

If `--corpus <path>` was not given, ask:

> Any local document corpus to include (PDF/EPUB/Markdown/text/HTML folder)? [Enter to skip]

If given, verify with `Glob`/`Read` that it's a readable directory. If not
given or unreadable, skip `offline-researcher` entirely for this run.

## Step 4 -- Dispatch research agents

Dispatch in the **same turn** (parallel):
- `Agent(web-researcher, {topic, output_dir, topic_slug})`
- `Agent(offline-researcher, {topic, output_dir, corpus_dir, topic_slug})` -- only if a corpus was given

Wait for both to report back their written note paths.

## Step 5 -- Synthesize

1. `Read` every note path returned.
2. `Glob` `output_dir` for any existing note that looks like it already
   covers this same topic (similar title/tags). If found, ask the user
   whether to link to it (`related:` wikilink) instead of creating a
   duplicate synthesis note.
3. Otherwise, `Write` one merged note, `<Topic> - Research Summary.md`, in
   `output_dir`, with frontmatter `type: research-note`, `source_modality: mixed`
   (or `web`/`offline` if only one ran), `related:` linking both source notes,
   and a body that synthesizes both into one coherent summary -- don't just
   concatenate them.
4. If `output_dir` contains an `.obsidian` folder, also create/refresh a
   simple `.base` view file scoped to `tags contains "topic/<slug>"` so the
   vault's Bases plugin can browse this topic's notes; otherwise skip this
   silently (not every output location is a vault).

## Step 6 -- Report

List every file written (with full paths), the output directory, and a
short summary of what was found. If either research agent found nothing
credible, say so plainly rather than padding the result.
