---
name: research-graph
description: Use when adding research stages to the directed history graph, tracing dependencies, recording decisions or supersession, or repairing orphan notebooks and invalid graph relationships.
---

# Maintain directed research history

Resolve `PLUGIN_ROOT` as two levels above this skill folder. Read its
`references/research-contract.md`, especially edge direction and migration rules.

Load all registry IDs and edges before adding relationships. Each node represents
a historical stage or run, with a permanent ID independent of its title. Each
notebook has exactly one node. Use source-backed dates for imports and disclose
unknown chronology rather than fabricating an earlier timestamp.

Use `new` or `register --record RECORD.json`, then `link --earlier ID --later ID
--relation RELATION --rationale REASON`. All arrows go earlier → later, including
`prerequisite_for`. Cite old material within notebook prose; create a later
decision node when recording a validation/refutation. Iteration creates nodes,
not cycles. Preserve failed and superseded branches.

Run the CLI's `validate` then `build`. Inspect `graph.html`, `graph.json` and
`graph.mmd`; verify branches, merges and predecessor/successor navigation. Resolve
duplicate IDs, missing endpoints, unregistered notebooks, chronology errors and
cycles using the underlying evidence. Never drop inconvenient history to pass.

Return changed nodes/edges with reasons and a coverage count. For delegated work,
the `research_graph_curator` role proposes changes for the single registry writer.
