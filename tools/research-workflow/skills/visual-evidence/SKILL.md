---
name: visual-evidence
description: Use when preparing experiment figures, interactive diagrams or replay assets, capturing engineering screenshots, or auditing visual evidence before research publication.
---

# Record visual experiment evidence

Resolve `PLUGIN_ROOT` as two levels above this skill folder. Read
`references/visual-evidence.md` for metadata, policy and capture examples.
The `experiment_visual_recorder` owns figures, actual screenshots and their
provenance; the integration owner serializes registry changes. When that role
is unavailable, the active agent reads its TOML and assumes the same ownership.

Before execution, register the planned stage. Show a clearly labeled design or
procedure diagram, with no invented observations. The scaffold supplies a planned
diagram when no custom diagram is recorded. After execution, prepare a readable
figure with units, thresholds, scope and links to the actual hashed raw inputs/
results. Capture a separate actual screenshot of the experiment, replay or
result viewer using available browser/application capture tools. Inspect it.
An exported plot, synthetic image or diagram is not a screenshot.

For interactive demonstrations, preserve the actual viewer/diagram code, inputs,
raw results and dependency assets at immutable paths or pinned revisions. Record
renderer/runtime/exporter versions and label replay versus live execution.
Operate representative controls, inspect the changed state and provide a readable
preview plus direct viewer and raw-evidence links. Hand these assets and provenance
to Pages/showcase curation; archive outgoing edition dependencies before replacing
current views. Interactive assets supplement required figures and screenshots.

Record capture tool and exposed version, actual capture timestamp, and the exact
source repository/commit/path displayed. For an unexposed capture-tool version,
use null with `unknown_reason`. Identify replay, new execution and page-appearance
captures in `capture.context`; page appearance alone does not establish a run.
Keep the original simulator/tool manifest and source hashes unchanged. A later
capture has its own provenance; it does not reveal a missing historical version.

Add image and raw artifacts with hashes, then propose `visuals` metadata and
apply it through `amend`. New execution gets a new stage. A missing screenshot
stays a named coverage gap; never create a substitute to pass the gate.

For projects adopting this requirement, explicitly enable `visual_policy` with
the current legacy IDs. Backfill all selected legacy records through `amend`
before adding their IDs to `required_ids`; every amendment validates the entire
registry. All subsequent IDs are gated automatically. Run `visual-audit`,
`validate` and `build`; inspect inline images,
full-size/raw links, captions and capture provenance in the actual renderer.
Return stage IDs, evidence paths, capture source/tool/time, checks and gaps.
