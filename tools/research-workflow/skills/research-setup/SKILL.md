---
name: research-setup
description: Use when connecting lab and documentation repositories to a research notebook workflow, or setting up this plugin for a new engineering project.
---

# Set up research workflow

Resolve `PLUGIN_ROOT` as two levels above this skill folder. Read
`references/research-contract.md` at that root before creating project data.

1. Identify the intended lab and documentation roots from the user's request,
   Git remotes and repository guidance. Read each repository's `AGENTS.md` and
   current handoff. Keep existing source evidence and publishing scripts.
2. Inventory existing notebook/report URLs, execution manifests and version
   records. Separate existing executed research from planned work. Produce a
   migration map before moving pages; unresolved dates or versions remain gaps.
3. For a fresh documentation root, run
   `python3 "$PLUGIN_ROOT/scripts/research.py" --root "$DOCS_ROOT" init --name "Project name"`.
   Add actual repository URLs and roles to `research/project.json`; use the
   two-repository example in `examples/crawler/research/project.json` in the
   marketplace as a reference. Keep local absolute paths out of shared config.
4. Install custom agent definitions when requested with the CLI's
   `install-agents` command against the target root. Agent files are not
   automatically registered by plugin installation. Existing files cause a
   conflict; inspect them before merging. Use `agents/README.md` for role routing.
5. Create the first planned notebook with `new`, then run `validate` and `build`.
   Return the actual roots, created records, preview path and migration gaps.

Setup is complete when project config identifies both roles, every imported
notebook has one stable graph ID, and validation passes. Publishing, scheduling
and migrating the existing website occur only within the user's requested scope.
