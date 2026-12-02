# Engineering milestone overlay, version 1

Read `research/registry.json` as immutable historical identity and execution context.
Use `research/hierarchy.json` for target hierarchy, classification and acceptance.
The overlay never changes old dates, statuses, evidence kinds or chronological edges.

## Target records

`milestones` is a list of unique stable IDs, disjoint from research node IDs. Each
has `id`, `title`, `level`, `parent`, integer `order`, `goal`, and `acceptance`.
There is exactly one product root. Systems belong to the product; subsystems
belong to systems. These levels express scope, not age or proof of completion.
Optional `views` list local project-relative visual/report references, each with
`label`, `path`, `kind` (image or page), and `description` stating evidence scope.
Existing plot, CAD, breadboard and screenshot URLs stay in place.

Each acceptance gate has `id`, `criterion`, `minimum_evidence`, `verdict`,
`evidence` (research IDs), and `rationale`. Verdicts are pending, pass or fail.
Evidence requirements are documentation, simulation, bench or field. Each passed
gate needs explicit completed evidence meeting its requirement; references to
evidence alone do not establish that its scientific conclusion meets the criterion.
The curator reviews the actual result and records why it meets the criterion.
The requirement is a minimum evidence tier, not automatic proof: a field result
still must address the exact criterion. References and breadcrumbs cannot pass
gates or independently advance derived readiness.
Systems require at least one bench/field gate; the finished product requires a
field gate. Set quantitative thresholds from requirements or preregister their
selection as unresolved work; never invent measured performance.

Readiness is derived: complete requires every local gate passed and every child
complete. A failed gate/blocked child produces blocked status. Available completed
evidence/integration work or an active child produces in-progress; otherwise planned. Display gate
counts and actual evidence scope rather than a fabricated completion percentage.

## Classifying existing research nodes

`classifications` maps every registry ID exactly once to `kind`, `milestones`
(nonempty target IDs), and `rationale`. Multiple target associations are allowed.

| Kind | Classify by the record's actual deliverable |
| --- | --- |
| evidence | A bounded simulation, measurement, test or component result |
| integration | A cross-component study, integrated replay or integration decision |
| reference | A tool catalog, parts/manual source collection or reusable lookup |
| breadcrumb | Provenance, publication, planning or process history |

An integrated simulation remains simulation evidence. Documentation completion
means a document was completed. Planned work retains its status and supports a
future acceptance plan; it is not a passed gate. Preserve negative and superseded
results in the associated evidence list.

## Relationships and presentation

`supports` connects a classified record to its target; `part_of` connects child
targets toward the containing system/product. Original chronological edges are
exported separately. The milestone graph shows targets first and exposes their
evidence lists; the historical graph continues to show research progression.

The sidecar declares `schema_version: 1`, `output` (a new generated directory),
`milestones`, and `classifications`. The CLI reads the historical output location
from `research/project.json`. Run `milestones.py --root ROOT validate` and `build`.
Set optional `home_page` in project.json for an existing site homepage; otherwise
Project links to the historical notebook index, which the research builder owns.
Its HTML, SVG and JSON views sort by hierarchy and readiness, then explicit order
and stable ID. A fresh recent record never adds itself to main navigation.

Existing-site integration preserves page URLs and notebook IDs. A compact main
menu points to Project, Systems, Evidence and History. Experiment details, visual
exports and references are linked under the applicable system/evidence view.
Story writing is optional and does not change acceptance verdicts or statuses.
