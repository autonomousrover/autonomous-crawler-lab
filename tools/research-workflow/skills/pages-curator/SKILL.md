---
name: pages-curator
description: Use when organizing GitHub Pages research notebooks, adding navigable stage pages, integrating graph navigation, or checking an existing research site's structure before publication.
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

For an existing site, integrate generated output in a deliberate subtree and
preserve legacy URLs or redirects. The generator does not migrate existing pages.
Use `references/pages-workflow.yml` only when the generated site should become
the deployment artifact. Keep publishing within the user's requested scope.

Return page/graph coverage, version gaps and a local preview or actual published
URL. The `research_pages_curator` role owns generated pages and navigation; one
integration owner commits coordinated lab evidence and documentation changes.
