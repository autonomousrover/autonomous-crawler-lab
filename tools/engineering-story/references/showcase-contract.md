# Presentation overlay contract, version 1

The overlay is opt-in. `research/registry.json` remains authoritative for
experiments; `research/hierarchy.json` remains authoritative for scope/readiness.
The showcase is an editorial view, not a new experiment or proof of acceptance.
The Pages curator integrates generated sections in the site's real builder.

## Files and ownership

| File | Owner / meaning |
| --- | --- |
| `research/software.json` | Pages curator maintains tool inventory and official sources; usage is derived |
| `research/showcase.json` | Single integration writer; output, full research graph route, ordered edition references and SHA-256 hashes |
| `research/showcases/ID.json` | Immutable edition; appended by `record`, never reused for a later edition |
| Archived HTML, previews, viewers and assets | Versioned project files outside generated output; immutable paths or commit-pinned source |
| Generated output | Separate marked subtree with homepage gallery/table, software page, History page and showcase JSON/Mermaid graph |

`engineering_showcase_curator` selects; `research_pages_curator` integrates,
publishes and archives; `experiment_visual_recorder` prepares verified interactive
assets and captures; the graph curator preserves experiment lineage. One writer
serializes shared metadata. Read role TOMLs as guidance if custom roles are absent.
The plugin never runs viewers, captures screenshots, publishes or schedules work
on its own. Installation does not install standalone custom-agent roles.

## Software index

Copy `templates/software.json` and `templates/showcase.json` into the project's
`research/` directory. Set the latter's `research_graph` to the existing full
graph HTML path and `output` to an unused dedicated output directory. Build the
research notebooks first so local notebook links exist.

Each tool has a stable `id`, display `name`, exact registry-name `matches`,
`repository_url`, `documentation_url` and `license_evidence` (official license
source). Verify source ownership, license and live availability. For example,
a catalog entry for an evaluated candidate has this shape; the entry alone
claims no use or endorsement:

```json
{
  "id": "mujoco",
  "name": "MuJoCo",
  "matches": ["MuJoCo", "mujoco"],
  "repository_url": "https://github.com/google-deepmind/mujoco",
  "documentation_url": "https://mujoco.readthedocs.io/",
  "license_evidence": "https://github.com/google-deepmind/mujoco/blob/main/LICENSE"
}
```

The simple table has Software, Repository / documentation, Used in experiments.
Place the table itself prominently on the homepage with a stable
`simulation-software` anchor; it is not merely a link to a buried reference page.
Include considered but unused tools and display N/A. Usage joins exact software
aliases to running/completed/failed/superseded simulation/bench/field records
with a recorded version and evidence pointer. Documentation-kind design, layout
and analysis stages also count when sources, artifacts and all software versions/
evidence are recorded: this includes actual CAD/layout, export and visualization
work. Keep their documentation evidence label; using KiCad or rendering Three.js
does not establish a fabricated board, measured result or a new physics run. A planned entry, reference link,
installed package or available viewer does not demonstrate experimental use.
Plain documentation references remain cataloged but do not demonstrate tool execution.

Account for every registry software name in the catalog or `excluded_software`,
a name→reason map for proprietary tools or unresolved license/source identity.
An exclusion is a visible audit decision, never a way to hide used open-source
tools. Resolve unknown license cases before advertising them as open source.
Exact versions and historical environments stay in the experiment notebooks.
The structural checker cannot establish a license's legal meaning or prove use;
evidence-audit checks those claims against actual run manifests.

## Edition record

A draft JSON object contains:

| Field | Required meaning |
| --- | --- |
| `id` | Permanent lowercase ID, maximum 80 characters |
| `published_at` | Confirmed source-backed ISO timestamp with timezone; null only for an unrecoverable historical date |
| `publication_status` | Optional `confirmed` or `recovered`; `prepared` is rejected from recorded history |
| `presentation` | Optional original ordered display cards before archive path relocation; `record` canonicalizes pinned viewer source/hash, checks claims/content against replay cards, and preserves preview path identity |
| `recorded_at` | Actual archival timestamp with timezone, distinct from publication |
| `date_evidence` | Publication source or explicit unknown-date/recovery explanation |
| `replaces` | Immediately previous edition ID, or null for first recoverable set |
| `change_summary` | Why selection changed; initial recovery boundary and missing history |
| `source` | Homepage `repository`, full 40-character `commit`, repository-relative `path` |
| `homepage_snapshot` | Preserved HTML `{path, sha256}` |
| `assets` | Array of additional archived `{path, sha256}` dependencies, including viewer data/scripts/styles/fonts/models as applicable |
| `cards` | Ordered array of 3–4 distinct registered executed experiments (legacy recovery exception below) |

A recovered historical edition may add `legacy_import` with an explicit
explanation of missing mappings/assets or the original smaller/larger selection.
These imports precede all modern editions. Preserve original selection size;
`cards: []` is allowed when only the frozen homepage can be recovered. Mapped
cards still require real evidence; unknown cards remain in the archived HTML,
not fabricated experiment records. The history renderer discloses the limitation
and links the preserved homepage. New published editions require 3–4 cards.
Known publication dates must remain ordered even across unknown-date imports.

Each card has `node_id`, `title`, `caption`, `why_featured`, `preview` as
`{path, sha256}`, `experiment_page` as local canonical notebook/results HTML,
and `interactive` as `{path, source}`. The interactive source uses the same
repository/commit/path shape. Site-rendered `scope_label` and `results_page` are
optional display metadata included in fingerprints; missing legacy values remain
explicitly unknown rather than inferred. Declared result destinations must exist.
Explain modeling/measurement scope and actual
finding in the caption; render scope/status from the frozen experiment metadata.
The preview must be one of that experiment's registered hashed artifacts.
`record` freezes the whole experiment record and software catalog and adds the
viewer's HTML hash. A later registry correction does not reinterpret an old set.

Archive the actual interactive viewer and its complete dependency/data closure
at edition-specific paths. Pin renderer/exporter/runtime versions in evidence.
The local viewer, HTML snapshot and declared assets are hash-checked every build.
Review HTML/module/CSS/network dependencies in a browser: the checker does not
crawl JavaScript imports, verify screenshot authenticity, prove scientific claims
or freeze mutable third-party CDNs. Vendor dependencies or immutable revisions
are needed for a replayable archive. The archived homepage snapshot preserves
appearance/copy/order as published; historical gallery links retain canonical
notebook destinations plus the frozen source commit for reconstruction.

Every card offers experiment results/notebook, a working interactive demonstration
and the research graph. Preserve screenshot/figure provenance requirements;
interactive diagrams supplement the visual evidence policy. If no working
interactive view exists, prepare and verify one before featuring that experiment.

## Publication gate

Every new major experiment published with an interactive visualization requires
homepage demonstration review plus software-table reconciliation. Retaining the
current selection is a valid reasoned outcome; skipping review because no card
changed is not. See [publication-plan.md](publication-plan.md) for the executable
read-only gate, fingerprint identity and builder integration.

Every featured selection/order, preview, headline or claim change triggers
preservation of the actual outgoing confirmed state before replacement. An old
archive with different copy/source/content cannot satisfy this. Preserve an
additional source-backed checkpoint rather than rewrite an immutable record.
Older breadboard work may be related-history links; keep original evidence and
uncertainties visible rather than claiming schematic/layout images prove bench
operation.

## Prepare, publish and preserve

1. Inventory source history and recover the first available feature set. Preserve
   the source-backed selection and explain the recovery boundary. Never infer an
   earlier publication date from today's capture time. For earlier sets outside
   the modern card/evidence contract, use `legacy_import` with the recovery gap
   and preserve original HTML/selection rather than fabricate experiment cards.
2. Archive the outgoing homepage, captions, order, previews, viewer/data assets
   and source revision before replacement. Existing archives and edition files
   remain unchanged; changed findings/presentation get a new ID.
3. Prepare proposed cards, review decisions and index changes. Run the publication
   plan gate before replacement. Preview unrecorded proposal output in an isolated
   copy; a local preview is not a historical unknown-date publication. Never append
   a prepared edition to confirmed history. `record` rejects explicit `prepared`
   status; `confirmed` requires a publication timestamp.
4. Integrate the gallery below the hero, software table near the top, then the
   existing product/system hierarchy. On History place the dated edition galleries
   and directed progression above the full original research graph. Preserve URLs.
5. Run evidence, overlay and site checks; inspect the actual views. Publish only
   within the parent task's authorization. Confirm the deployed source revision.
6. Record confirmed publication time/source (or a disclosed historical unknown),
   append the immutable edition, rebuild history and publish that archive update.
   If publication fails, report the actual state; retry the same intended edition
   after checking deployment rather than inventing another publication event.

The progression is first recoverable set → subsequent set → current set. Each
edge is `replaced_by`, earlier→later; consecutive sets form a chain. This graph
records presentation changes separately from experimental dependencies. The full
research DAG, failed branches and exact run history remain intact. The renderer
supplies clickable edition progression, galleries, previous/next navigation,
JSON and Mermaid, followed by the full research graph in an iframe and a direct
link. Existing-site integration may embed the existing graph instead.

## CLI and integration checks

Set `SCRIPT` to this plugin's `scripts/showcase.py` and `PROJECT` to the existing
project root. Then run:

```sh
python3 "$SCRIPT" --root "$PROJECT" validate
python3 "$SCRIPT" --root "$PROJECT" record --draft /absolute/path/to/confirmed-edition.json
python3 "$SCRIPT" --root "$PROJECT" build
python3 "$SCRIPT" --root "$PROJECT" build --check
```

`record` validates prior editions before appending, refuses an existing edition
path/ID and updates only the showcase manifest; it does not amend experiments.
Commit before coordinated writes, use one writer and recover interrupted writes
from Git. `build` is deterministic, refuses an unrelated output directory and
never rewrites the site's homepage automatically. It renders `index.html`,
`software.html`, `history.html`, `graph.json` and `graph.mmd` in a marked subtree.
Adapt sections through the actual site template rather than hand-editing generated
HTML. Do not use generated output as archive/evidence input. Metadata paths use plain
filesystem spelling, including literal spaces; URL-encoded path aliases are
rejected to keep hash, overlap and generated-link checks consistent.

The generated table joins canonical stage routes under `research/project.json`'s
`output`, or `history` when absent. Featured experiments use their explicit
`experiment_page`. Check alternate-site route mappings during integration.

Before a site publication, verify: 3–4 cards and working viewers; labels/claims
match evidence; homepage software table and usage/N/A; all local/external links;
archived asset hashes; earliest and current sets; directed history above the full
research graph; desktop/mobile operation; existing menu, system pages and old
experiment URLs. Run research/milestone validators and existing site build/link
checks in addition to this overlay. Return coverage, source revisions, actual URLs
and explicit gaps. Structural validation alone does not prove interaction works.
