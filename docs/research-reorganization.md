# Research organization and migration — 2026-12-01

The local Research Workflow plugin is installed. This migration organizes the lab
first, then publishes the same stable research IDs in the documentation website.
Numerical models, inputs, traces, CAD geometry and earlier notes retain their paths.

## Design

`research/registry.json` is the stage and directed-lineage register.
`research/notebooks/` contains experimental-notebook summaries linking full notes
and every original artifact at immutable producing snapshots. Git dates identify
the first committed evidence, not unrecorded execution times. The numerical
manifest's actual run timestamps and exact versions remain the execution record.
Hypotheses reconstructed during import are labeled retrospective.

Existing notes remain detailed subsystem reports. The source map assigns every
experiment module, note and PCB helper to a stable stage. Planned physical work
is recorded separately from executed simulations and preliminary CAD.

The project vendors a hash-pinned copy of the plugin runtime so public-repository
CI and report generation need no access to the private marketplace. Five Codex
agents are installed locally in `.codex/agents/`; skills come from the installed
plugin. One writer integrates registry changes.

## Implementation and checks

1. Import original Git snapshots, exact recorded tools, part/manual references,
   all raw artifacts and meaningful failed outcomes; register planned measurements.
2. Verify every pinned artifact against `git show COMMIT:PATH`, stage/source-map
   coverage, numerical input hashes and vendored runtime hashes. Build the graph.
3. Run the existing lab test suite; numerical sources are unchanged so this
   migration does not rerun and overwrite prior experiment outputs.
4. Commit and push the lab. Import its committed research registry into the
   documentation repository, retain every existing public URL and attach stage
   facts and graph navigation. Build and verify the live Pages deployment.
