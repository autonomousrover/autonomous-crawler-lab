# Major interactive experiment publication

This is a pre-publication gate for the actual site builder. It performs no
capture, deployment, Git write, role installation or scheduling. Its `ready` means
the declared review/preservation checks passed, never that publication happened.
The parent request supplies publication authorization. Agent TOMLs are optional
distribution assets; when unavailable, read them and assume the relevant ownership.

For each new major experiment with an interactive visualization, the Pages curator
and showcase curator review homepage demonstrations and reconcile the software
catalog/table as part of publication. Choose 3–4 compelling demos; retaining the
selection is valid with a rationale. Decide which new work is major from its
engineering scope and the user's intent, not its file type or recency. Include
all such experiments in `publication_experiments`; the helper cannot discover
unlisted publication work or judge scientific importance.

## Input

Call `plan_publication(root, proposal)` from the actual builder, or:

```sh
python3 "$SCRIPT" --root "$PROJECT" plan-publication --proposal /absolute/proposal.json --check
```

The CLI emits JSON; `--check` exits nonzero when blockers remain. Without it,
blocked plans can be inspected without modifying anything. JSON shape:

```json
{
  "cards": ["ordered proposed card objects from showcase-contract.md"],
  "current_confirmed": {
    "edition_id": "existing-edition-id-or-null",
    "cards": ["actual outgoing display card objects"]
  },
  "publication_experiments": [
    {
      "node_id": "new-major-experiment",
      "major": true,
      "interactive": {
        "path": "demos/new-viewer.html",
        "source": {"repository": "https://github.com/example/lab", "commit": "full-40-character-commit", "path": "viewers/new-viewer.html"}
      }
    }
  ],
  "reviews": [
    {"node_id": "new-major-experiment", "decision": "retain-current", "rationale": "Current demonstrations still explain the integrated system best."}
  ],
  "software_reconciled": true
}
```

The strings standing for card objects/commit are explanatory placeholders; use
actual source-backed metadata. `current_confirmed.edition_id` is JSON `null` when
unarchived; `cards: []` denotes no previous showcase. If an outgoing presentation
exists but has never been archived, supply its actual cards and a null edition ID.
`feature` is required when the reviewed node is in proposed cards; otherwise use
`retain-current` and explain why the strongest selection remains. Related-history
links can carry older breadboard evidence without consuming a featured slot.

Reconciliation means inspecting recorded software names/versions/evidence,
checking catalog aliases/exclusions and updating actual homepage usage links/N/A.
Executed documentation-kind design/layout/analysis records with source, hashed
artifacts and exact software versions/evidence count. References, installed tools
and planned records do not. A schematic remains design evidence; actual breadboard
assembly/testing requires its own physical evidence. No evidence-kind promotion
is implied by counting tool use.

## Fingerprints and preservation

The plan emits `proposed_fingerprint`, `current_fingerprint`, `changed_fields`,
`review_required`, `software_usage`, `preservation_required`, `preserved_edition`,
`blockers`, `ready`, `state: prepared`, and `published: false`.

Display identity includes ordered experiment IDs, titles, captions, selection
rationales, evidence `scope_label`, `results_page` destination, preview path/hash,
notebook route and pinned interactive source/hash. Missing optional scope/result
fields are explicit JSON nulls, never an invented label or notebook-route fallback.
The current site adapter's visible claim/link fields must all be represented.
It excludes live registry metadata and local viewer replay path, so relocating a
byte-identical viewer with the same pinned source does not invent a presentation
change. Different pinned source/content still changes identity. Explicit viewer
`sha256` fields retain pinned identity; when absent, hashes come from local files.
Proposed live viewers with explicit hashes must match their files. Do not replace
pinned provenance with today's tool/runtime/source metadata.

Any display change with an existing outgoing set requires a validated immutable
edition whose identity matches `current_confirmed.cards`. A matching ID alone is
insufficient. Archive current confirmed HTML, previews, viewers and full dependency
closure before replacement, record its source-backed checkpoint, then rerun the
gate. If an old archive's source/content differs, preserve another checkpoint;
never alter its immutable record or loosen identity matching to force success.

When archive replay paths move, pass original outgoing cards as `presentation`
in the confirmed edition draft. `record` canonicalizes them, verifies identical
card IDs/order/claims, preview content and pinned viewer source/content against
the archived cards, and preserves original preview path identity. Only replay
viewer paths and archived preview paths may differ. Existing editions without
this optional field derive display identity from their frozen cards. For older
canonical presentation dictionaries that omitted scope/result fields, use
`edition_presentation(root, edition)`: it recovers each absent field only from
that edition's immutable frozen cards. If neither record contains it, the value
stays null. An explicit stored null is not replaced with a known value. This
normalization changes no stored bytes and never relaxes viewer source/hash checks.
Site adapters must use `edition_presentation` when matching archived identities,
rather than passing a stored legacy dictionary directly to `presentation`. Archive
capture/dependency closure remains the site's responsibility; the helper validates
declared hashes rather than inferring whether HTML or a claim was truly published.

## Integrate and finish

Run the gate from current builder inputs immediately before deployment. Keep the
plan with reviewable publication artifacts; do not append it to showcase history.
Clear blockers by performing the review, reconciling the table and preserving the
outgoing confirmed presentation. Validate research/overlay/site output, operate
viewers and inspect desktop/mobile/history links before authorized publishing.

After successful deployment, verify its source revision and source-backed time,
then append the confirmed edition and publish the history update. A prepared or
failed deployment remains prepared: do not label it published, invent a date, or
use `published_at: null` as a preview loophole. Null dates are for disclosed
historical recovery only. `record` rejects `publication_status: prepared` and
requires a timestamp for explicit `confirmed`. A failed archive update leaves a
confirmed deployment with archive work pending; report and complete that work
within the existing authorization. Recheck deployment before retrying, preserving
the same intended event rather than inventing duplicate editions.
