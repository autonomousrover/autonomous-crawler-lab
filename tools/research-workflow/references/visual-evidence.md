# Visual evidence contract (optional schema-1 extension)

`visuals` is an optional node array. Its omission preserves historical schema-1
registries and all original source/artifact hashes. Once present it is validated,
even without a project policy. Each entry has:

| Field | Contract |
| --- | --- |
| `kind` | `diagram`, `figure` or `screenshot`. Planned status/evidence accepts diagrams only. |
| `artifact` | Exact `path` of one of this node's hashed artifacts. Image formats: SVG/PNG/JPEG/WebP; screenshots must be raster. |
| `alt`, `caption` | Nonempty accessible text and evidence explanation. Include figure units, thresholds and modeled/measured scope in the caption. |
| `raw_artifacts` | Array of this node's hashed artifact paths, distinct from the image. Required and nonempty for figures/screenshots; optional for diagrams. |
| `capture` | Required only for screenshots; shape below. |

Figure and screenshot image hashes must differ. Each stage page embeds visuals
with captions, full-size links, raw evidence links and image hashes. Capture
provenance appears separately from original execution software metadata. Planned
pages without custom visuals get an explicitly labeled procedure diagram;
terminal documentation pages get a question/lineage/outcome context diagram,
explicitly labeled as no experiment result evidence. Historical executed pages
without visuals show a coverage gap. The documentation diagram retains a notice
that no result figure or screenshot has been recorded.

Illustrative screenshot metadata shape (these names and values are not evidence):

```json
{
  "kind": "screenshot",
  "artifact": "research/evidence/stage-a/replay-screen.png",
  "alt": "Replay viewer showing the recorded trajectory and time axis",
  "caption": "Recorded simulation replay; no new physics run or hardware measurement.",
  "raw_artifacts": ["research/evidence/stage-a/trace.csv"],
  "capture": {
    "source": {
      "repository": "https://github.com/example/lab",
      "commit": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "path": "reports/stage-a/replay.html"
    },
    "captured_at": "2026-12-01T10:00:00Z",
    "method": "browser-screenshot",
    "tool": {
      "name": "CUA browser capture",
      "version": null,
      "unknown_reason": "Capture API does not expose browser engine/API version"
    },
    "context": "Displayed the committed replay with source data; capture is later than the original run."
  }
}
```

For a figure, use `kind: figure`, identify its image and actual raw data, and omit
`capture`. Record producing plot/runtime versions in the stage software manifest
when relevant. For a screenshot, `method` is `browser-screenshot`,
`desktop-screenshot` or `application-screenshot`; use an exact exposed capture
tool version or null plus a specific `unknown_reason`. Timestamp needs timezone.
The capture source is the actual version displayed, including the viewer/report
path, and may differ from the original simulation source. Commit the rendered
preview/raw evidence first when necessary, then capture that exact revision and
complete the record. Do not infer an old tool version from today's environment.

Remote visuals reference ordinary repository+commit artifacts without changing
their hashes. GitHub/GitLab images embed immutable raw URLs, not HTML blob URLs.
Local images and raw data are copied to the generated site's `sources/` tree.
The remote artifact's `path` names the file at its pinned commit, not a current
working-tree mirror: later runs may overwrite that working path. Local bytes are
checked only when the artifact explicitly declares `local_mirror`, a separate
project-relative path whose file must exist and match the artifact's SHA-256.
For example, `"local_mirror": "research/pinned/stage-a/trace.svg"` declares a
verified local copy; it must remain outside generated output. Without an explicit
mirror the offline validator checks reference shape and declared hash, not remote
or current working bytes. The evidence auditor must compare `git show COMMIT:PATH` with the recorded
SHA-256; `visual-audit` reports remote visual hashes needing this audit. Other
repository hosts need locally available image artifacts for inline rendering.

## Opt in and migrate without rewriting history

First set `research/project.json` explicitly with all currently registered IDs as
the frozen compatibility list and no migration requirements:

```json
"visual_policy": {
  "schema_version": 1,
  "legacy_ids": ["stage-a", "stage-b"],
  "required_ids": []
}
```

Run `visual-audit`, then backfill the selected legacy stages with actual hashed
figures, screenshots and provenance using normal `amend --patch` operations.
Keep those IDs exempt until **all selected legacy records** have complete valid
visual metadata. Run `validate` and `build`, inspect the pages, and only then add
those IDs to `required_ids` (for example `["stage-a", "stage-b"]`) and validate
again. Do not activate requirements for several incomplete legacy records before
serial amendments: every amendment validates the entire registry, so the remaining
incomplete required records would block the first update. The publication gate
remains strict throughout; backfill under the explicit compatibility list rather
than bypassing validation or relabeling completed work as planned.

The policy requires **both a figure and a distinct actual screenshot** for
`completed`, `failed` or `superseded` simulation/bench/field records when their ID
is absent from `legacy_ids` or present in `required_ids`. It applies to validate,
build and metadata mutations. New IDs are gated regardless of backdated
timestamps. Planned/running records may be saved before capture. The legacy list
must name existing records; future required IDs may be listed before creation.
Do not append future IDs to the legacy exemption list. Removing a policy removes
the gate, so include the explicit policy in the project's versioned guidance and
normal review. Existing projects without a policy remain compatible.

Use `scripts/research.py --root ROOT visual-audit` for a read-only JSON report
of all terminal experiment gaps, including exempt legacy work. It validates
metadata and hashes but bypasses only the missing-visual policy gate so migration
can be audited before it is complete. It never creates evidence. Add real figures
and captures through normal artifact and `amend --patch` workflows, then run
`validate` and `build` and inspect the changed pages. Do not replace existing
source snapshots to make a later screenshot look contemporaneous.

The validator enforces structure and available byte hashes. It cannot establish
that an image truly depicts an experiment, that a declared timestamp is truthful,
or that a caption interprets the data correctly; the visual recorder and evidence
auditor own those checks. A page-appearance capture cannot substantiate physical
or simulation claims without its linked execution evidence.
