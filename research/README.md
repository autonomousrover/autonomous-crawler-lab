# Research register and experimental notebooks

Start with the [stage register](registry.json), [forward work plan](roadmap.md)
and [notebook summaries](notebooks/). The public site presents the same stable
IDs in its [directed research history](https://pwdel.github.io/autonomous-crawler-docs/history/graph.html).

The register preserves the original infrastructure/simulation/CAD/export stages
and planned measurement tracks. A new [controller-centered program](controller-program.json)
starts with [EXP-001](notebooks/controller-command-replay-001.md), then queues
Pi lifecycle, direct GNSS wiring, camera capture, edge/cloud tradeoffs and integration.
Original detailed reports stay in `notes/`;
executable models stay in `experiments/`; inputs, raw traces and native CAD stay
in their existing directories. `source-map.json` assigns ownership to every
research module, note and PCB helper. This preserves reproducibility and old links.

Historical artifact references pin full commits and SHA-256 hashes. They remain
valid when a later run updates working output files. Run the audit against local
Git objects before publication:

```sh
python3 scripts/check_research.py
python3 tools/research-workflow/scripts/research.py --root . validate
python3 tools/research-workflow/scripts/research.py --root . build
python3 -m http.server 8000 --directory research-site
```

`research-site/` is a disposable local preview. The documentation repository
publishes the public history from a committed lab snapshot; it does not copy
large raw datasets into the website.

## Add the next stage

```sh
python3 tools/research-workflow/scripts/research.py --root . new --id measured-motor-001 --title "Measured motor baseline" --stage bench-test --after bench-drive-stop --question "What are the measured winding and drive parameters?"
```

Complete its hypothesis/criteria before execution; capture exact tool and hardware
versions, raw trials, failures, source snapshot and hashes. Commit model inputs,
tests, results and notebook together. Then `amend` its metadata from a JSON patch
and use `link` to connect evidence to the next decision. Keep earlier run IDs and
tool versions intact. The current importer is intentionally one-time; do not run
it over new research.

## Evidence limits and dates

Imported notebook hypotheses are retrospective reconstructions, not preregistered
predictions. Dates identify first/current committed evidence; the original run
manifest holds execution times. There is no inferred ordering among topics first
committed together. Numerical results remain uncalibrated model evidence; the
carrier is preliminary connector-only CAD and the replays are recorded states.
Candidate parts/manuals are references, not an inventory of validated hardware.

## Tooling

The locally installed `research-workflow` plugin supplies skills. Five custom
agent definitions live in `.codex/agents/`; a project config enables the plugin.
`tools/research-workflow/PROVENANCE.json` pins the vendored standard-library runtime
to its private marketplace commit so public CI needs no marketplace credential.
Only one integration owner writes the shared registry/event ledger at a time.
# System milestones

The combined project's authoritative milestone overlay lives in the documentation
repository: `../autonomous-crawler/research/hierarchy.json`, published at
https://pwdel.github.io/autonomous-crawler-docs/systems/ . Keep classifications and
acceptance there after the documentation importer syncs newly committed lab nodes.
Use Engineering Story's milestone-mapping and optional epic-story-writing skills.
The local vendored engine is under `tools/engineering-story/`; pass the docs root
when validating that hierarchy. Lab run completion does not finish a system gate.

Visual publication uses the visual-evidence skill and experiment_visual_recorder.
The versioned visual_policy freezes the pre-migration IDs; selected old experiments
are migrated and every new experiment is automatically gated. Run
`python3 tools/research-workflow/scripts/research.py --root . visual-audit` before
publishing. Actual captures and later renders retain separate provenance from
historical execution versions.
