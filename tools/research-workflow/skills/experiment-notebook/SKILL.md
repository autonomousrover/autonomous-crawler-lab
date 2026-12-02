---
name: experiment-notebook
description: Use when recording simulation, CAD/layout, 3-D export, bench or field work, or reconstructing the provenance of an earlier engineering experiment.
---

# Record an experimental notebook

Resolve `PLUGIN_ROOT` as two levels above this skill folder. Read its
`references/research-contract.md`. Use `templates/notebook.md` for every notebook.

Create/register the planned node before execution. Define hypothesis, units,
seeds, inputs, acceptance criteria and reproduction commands. Capture exact
runtime, simulator, layout/CAD, 3-D/export and relevant package versions in the
executing environment; attach version-command output or the execution manifest.
Historical records use the historical manifest, not today's installed tools.

Record actual source commit, input/result hashes, raw traces and failed cases.
**Required routing:** use the visual-evidence skill and assign
`experiment_visual_recorder` for figures, actual screenshots and capture metadata.
If delegation is unavailable, read that role's TOML and assume its ownership.
Preserve raw data and screenshot source revisions separately from run manifests.
Associate the record with its milestone when a project hierarchy is present.
Add exact component revision, product link and manual link, or explain why parts
are inapplicable. Keep assumptions, manufacturer specifications and physical
measurements separate. Recorded replay is not a new physics run. Routing/DRC is
not evidence of electrical safety or a fabricated working board.

After execution, fill every notebook section substantively. Use `amend --id ID
--patch PATCH.json` to update metadata with event history. A failed hypothesis can
be a completed experiment; execution failure can be marked failed. Preserve both
cases and exclusions. Missing versions or immutable evidence keep the record in
draft. New runs get new nodes and links; old results retain their original tools.

When publishing a new major experiment with an interactive visualization, hand
its stable ID and viewer/source metadata to pages-curator for required homepage
demonstration review and software-table reconciliation. Include CAD/layout/export
and visualization execution evidence without relabeling it as a physical test.
Publishing the notebook/viewer alone does not complete that publication workflow.

Run `visual-audit`, `validate` and `build`, inspect the generated notebook and graph registration,
and return the record ID, tool versions, evidence paths, interpretation and
remaining gaps. The `experiment_recorder` role owns notebook/provenance preparation;
the integration owner applies shared registry changes.
