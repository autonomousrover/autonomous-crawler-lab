---
name: pages-curator
description: Use when maintaining engineering GitHub Pages, interactive experiment references, a homepage software index, preserved showcase and research graph navigation, or publishing a major experiment with an interactive visualization.
---

# Curate GitHub Pages research

Resolve `PLUGIN_ROOT` as two levels above this skill folder. Read its
`references/research-contract.md`. Identify the site's actual build/publish path
before changing files. For this crawler's current report builder, preserve its
clean-lab requirement, commit-pinned source links and existing public URLs.

Inventory every research page, including simulations, layouts and visual exports.
When `research/hierarchy.json` exists, use Engineering Story's evidence-navigation
skill for system-first presentation. Keep the main menu at Project, Systems,
Evidence and History; place recent experiments under their associated system.
Preserve the historical DAG independently of milestone acceptance and hierarchy.
Map each to a registered notebook and stable ID. Pages must show stage/status,
dates, exact applicable tools/versions, source snapshot, parts/manuals, evidence
and next action. Draft pages show unknowns explicitly. Maintain index, graph and
earlier/later links from one registry rather than editing parallel lists.

Own published engineering references and working interactive diagrams/viewers,
alongside readable previews and screenshots. When Engineering Story is available,
read project-showcase and its showcase contract for the catalog/archive overlay.
Keep a permanent homepage table of open-source simulation software, official
repo/docs and linked actual experiment usage or N/A. Reconcile recorded tool
names/versions against the catalog, preserve unused candidates, verify official
source/license links and restore this table if a layout change removed it.
Count actual CAD/layout/export/visualization tool execution with source, hashed
artifact and version evidence, including documentation-kind design/layout/analysis
stages. Preserve evidence labels: tool use does not upgrade a design to bench
validation. Plain references, installed packages and proposed tools remain N/A.
Include older breadboard evidence as related-history/curated links where useful,
with honest source/date and physical-test boundaries; schematic alone is not bench
evidence. Keep stable experiment URLs and the full history graph.

On publication of every new major experiment with an interactive visualization,
trigger project-showcase review and software-table reconciliation as part of the
same publication. List each major interactive experiment and a reasoned decision
to feature it or retain the current selection. Retaining the cards still requires
the review and table update/check. When Engineering Story is present, run its
`showcase.py plan-publication --proposal FILE --check` in the actual builder or
publication preflight; follow its publication-plan reference. Recompute the plan
from current inputs immediately before publishing. A prepared plan is not a
published edition, even when all blockers are cleared.

Coordinate the showcase curator's selected 3–4 demos with the existing builder.
Any featured selection/order, preview, headline or claim change must trigger
outgoing-edition capture automatically. Match actual outgoing presentation/source
fingerprints against the preserved edition; a stale archive ID cannot satisfy
this check. If the current confirmed state differs from all archives, preserve
that source-backed checkpoint before replacement. Never amend an old immutable
edition to make it match. Before replacing them, freeze the outgoing set and recover the first source-backed
set, disclosing missing dates/assets. Preserve ordered captions, previews,
interactive viewers/data, source revisions and an archived homepage. Keep dated
showcase galleries and their earlier→later replacement graph above the full
historical evidence graph. Publish new editions without overwriting earlier ones.
The presentation overlay references experiment IDs; it does not change their
findings, versions, acceptance or dependency edges. If Engineering Story is absent,
preserve the same catalog/archive outputs in the site's supported format and
report unavailable automated overlay checks rather than dropping requirements.

**Required routing:** use visual-evidence and route stage figures, actual
screenshots and capture provenance to `experiment_visual_recorder`. When that
role is unavailable, read its TOML and assume the same ownership. Check the
project's explicit visual policy; use `visual-audit` to report legacy gaps.

Run `scripts/research.py --root ROOT validate` then `build`. Inspect the generated
index, graph, a planned notebook and each changed executed notebook. Check links,
images, hashes and HTML escaping. The scaffold validates local Markdown links;
Executed experiment pages need readable figures with units/scope, actual
screenshots and full-size/raw evidence links. Capture provenance must identify
the actual displayed source revision and remain separate from the original run.
Use browser/link tooling for external URLs and final hosted URLs. Keep raw HTML
out of notebooks; the built-in renderer supports headings, fenced code and links.
Run the showcase validator/build/check when the overlay is enabled. Inspect the
homepage table, every featured interactive view, usage links, earliest/latest
archived set and showcase progression above the full research graph on desktop
and mobile. Verify asset dependency closure and versioned viewer sources; an
image opening successfully alone does not verify a working interactive diagram.

For an existing site, integrate generated output in a deliberate subtree and
preserve legacy URLs or redirects. The generator does not migrate existing pages.
Use `references/pages-workflow.yml` only when the generated site should become
the deployment artifact. Keep publishing within the user's requested scope.

Return page/graph coverage, version gaps and a local preview or actual published
URL. The `research_pages_curator` role owns generated pages and navigation; one
integration owner commits coordinated lab evidence and documentation changes.
