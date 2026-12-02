---
name: project-showcase
description: Use when selecting homepage engineering demonstrations, maintaining an open-source simulation software index, preserving published showcase editions, or reviewing homepage demonstrations when publishing a major experiment with an interactive visualization.
---

# Curate project demonstrations

Read `../../references/showcase-contract.md` and target repository guidance.
Identify the actual site builder, registry, hierarchy and current homepage before
editing. The `engineering_showcase_curator` owns selection and proposed edition
metadata; the Pages curator owns site integration/publication. When delegation
is unavailable, read the role TOML and assume those responsibilities explicitly.

Every publication of a new major experiment with an interactive visualization
must review homepage demonstrations and reconcile the software table, even when
the four current cards remain best. Record a reasoned feature/retain-current
choice for that experiment; a new interactive page alone does not finish this
publication work. Use [the publication gate](../../references/publication-plan.md)
to prepare the plan and enforce outgoing-edition preservation in the site builder.

Select 3–4 compelling registered experiments using evidence maturity, integrated
behavior, visual clarity and a working demonstration. Favor meaningful progress
over recency. Failed experiments can be featured with honest findings. Each card
needs an accessible preview, plain-language finding, modeled/measured scope,
interactive demonstration, experiment notebook and route into research history.
Feature selection does not change experiment status or milestone acceptance.
Place older breadboard reports in related-history/curated links when they help
explain the current design. Keep original source/date gaps visible; schematic or
layout images alone do not prove physical assembly or a bench test. A related
link need not replace one of the strongest homepage demonstrations.

Maintain `research/software.json`: official repository, documentation, license
source and exact name aliases for each open-source tool, including candidates.
Derive usage from recorded experiment software/version evidence; candidates and
unexecuted tools display N/A. Executed CAD/layout/export/visualization stages
with source, artifact and exact version evidence count as actual software usage,
including documentation-kind design/layout/analysis records. Keep that evidence
label; KiCad layout and Three.js replay do not imply physical bench validation. Explicitly explain excluded proprietary/unknown
license tools. Keep exact run versions in notebooks, not a moving global version.
The homepage must contain the simple software/references/usage table itself.

Selection, order, preview, headline or claim changes automatically require
preserving the actual outgoing confirmed presentation before replacement. Compare
the publication plan's display fingerprint against the archived edition, not just
its ID; an older archive with different copy/viewer provenance is insufficient.
Keep prepared plans outside confirmed edition history; readiness never means
published. Confirm deployment source/time before appending the new edition.

Before replacing homepage features, preserve the outgoing set and recover the
first available historical set from source evidence. Record immutable ordered
editions with source-backed dates or explicit unknowns, pinned source, frozen
homepage/assets, captions, experiment snapshots and replacement rationale.
Follow the contract's prepare/build/publish/record sequence; do not announce a
publication before it happened. Preserve working viewers and their data/assets,
not only screenshots. Use earlier→later replacement edges in the showcase graph;
retain the full experiment DAG separately. Show edition galleries and a clickable
progression graph above the full historical evidence graph on History.

Use the companion `showcase.py` CLI to validate, record and render the overlay.
Integrate its generated sections in the existing builder: hero, featured demos,
software table, existing system/milestone hierarchy. Preserve existing public URLs.
Route interactive artifact preparation through visual-evidence, claim checks
through evidence-audit, navigation through evidence-navigation, and deployment
through pages-curator within the user's authorized scope.

Verify the catalog, usage destinations, current cards, every changed viewer,
archive hashes and progression links. Inspect homepage and History on desktop
and mobile; operate each viewer and confirm its recorded-data/procedure scope.
Report selected IDs, software usage/N/A, edition lineage, actual preview/published
URLs and remaining evidence gaps. Installing this skill schedules no maintenance.
