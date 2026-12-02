---
name: research-plan
description: Use when organizing an engineering build into research stages, selecting the next experiment, or reviewing dependencies and unresolved decisions.
---

# Plan research stages

Resolve `PLUGIN_ROOT` as two levels above this skill folder. Read its
`references/research-contract.md`, the target registry and the current project
handoff. Review completed, failed and superseded evidence before proposing work.
When `research/hierarchy.json` exists, identify the system/subsystem acceptance
gate each new stage informs and update its classification through Engineering
Story's milestone-mapping skill. Execution completion does not pass that gate.

For each next stage specify question, hypothesis, acceptance criteria, owner,
inputs, tools to select or pin, parts/manuals, deliverables and the decision its
evidence will support. Distinguish dependencies from a suggested work order.
Prefer the smallest experiment that resolves the next uncertainty.

Create planned nodes using `scripts/research.py --root ROOT new --id ID
--title TITLE --stage STAGE --after PREDECESSOR --question QUESTION`. Use `link`
to add other prerequisites with a rationale. All arrows run earlier to later.
Planning does not establish execution or validate a vehicle.

For coordination, use the `research_coordinator` role from `agents/` when installed.
When delegation is requested, bound each task to one node, assign file ownership,
and have one integration owner serialize registry and site changes. Return a
dependency-ordered plan with concrete completion criteria, unresolved evidence
and the next actionable experiment. Run `validate` after registry changes.
