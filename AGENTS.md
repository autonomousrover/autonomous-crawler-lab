# Engineering experiments

For milestone classification or optional epics/stories, use Engineering Story.
The authoritative combined-project hierarchy is in the sibling documentation
checkout at `../autonomous-crawler/research/hierarchy.json` (GitHub repository
`pwdel/autonomous-crawler-docs`). Associate new lab evidence there after syncing;
keep lab execution status separate from product/system acceptance. One integration
owner maintains the hierarchy; avoid a parallel milestone copy in this lab.

For research planning, recording, graph updates or publication, start with
`research/README.md`, `research/registry.json` and `research/roadmap.md`; use the
installed `research-workflow` skills and the project roles in `.codex/agents/`.
Keep stable stage IDs and exact historical tool versions. New runs get new nodes;
one integration owner serializes registry changes. Verify snapshot hashes with
`python3 scripts/check_research.py` before publishing. Original `notes/` paths
remain the detailed subsystem reports.

Before changing a subsystem, read its report in `notes/`, its input configuration and the corresponding tests. The current scope is ESP32 primary, Wi-Fi plus GNSS, and an externally switched secondary Pi; source requirements and manufacturer research are in the sibling `autonomous-crawler-docs` repository or its public GitHub copy.

Keep measured values, manufacturer specifications and modeling assumptions distinct. Preserve failed cases and raw traces. New model behavior needs limiting-case or conservation tests appropriate to that subsystem. Run `run_all.py` after related inputs change and inspect its version/input-hash manifest. Treat generated success metrics as evidence about the stated model, not proof of a real vehicle's capability.

Commit tested code, inputs, results and explanatory notes together. The documentation repository's `scripts/build_reports.py` publishes notes and figures from a committed lab snapshot. Keep `.venv` and `.tools` local. The PCB carrier routes external module interfaces; it is not a validated motor-stop or power-protection circuit.

Use Research Workflow visual-evidence and experiment_visual_recorder for every new
stage publication. Keep research/project.json visual_policy enabled; do not add
new IDs to its legacy exemption list. Completed simulations require a result
figure and a separate actual screenshot, hashed raw evidence and capture source,
time and tool provenance. Audit legacy gaps with visual-audit; preserve historical
software versions when capturing old results later.
