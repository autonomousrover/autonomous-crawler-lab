# Bounded interface and panel probe for planned 057

The probe reconstructs four interfaces from the frozen 056 design and separately replays the recorded assembly and roof STEP. It also reconstructs the supplier panel pose and writes fresh junction-only and full-panel coupons. The method uses the producer's non-destructive serial `raw("common", …)`, its padded parent window, existing witness helpers and unchanged STEP property gates. Every JSON payload declares component diagnostic scope and `eligible_final_verdict: false`.

## Hosted invocation

Use the pinned Linux native environment after verifying that both Git commits and their blobs are available. The existing parent directory can be runner scratch. The destination itself must be absent.

```sh
GIT_NO_LAZY_FETCH=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python -B -m experiments.mechanical_r2_interface_probe \
  --output "$RUNNER_TEMP/057-interface-probe"
```

The module resolves its source checkout from its own file. Git runs there with lazy fetch disabled. Producer and packet commits must already be available in that checkout. The shell command inherits the hosted environment's pinned Python 3.11.15, build123d 0.13.0, cadquery-ocp-novtk 8.0.1.1.0, NumPy 2.4.6 and SciPy 1.17.1. Upload the whole flat directory even if the probe exits nonzero. Exit 0 means the diagnostic reached its normal end and preserved its records. Investigate the recorded control agreements, subdiagnostic errors and null measurements independently.

## Inputs and identities

The producer is `ec3613b07d71b56f0af1f5e352ff44840919b4ca`. The recorded packet is `3c6a9e56c2b2158010849db401d04a96ad3782e5`. Source modules used at runtime must agree byte-for-byte with the pinned producer blobs and the recorded runtime manifest. The manifest records all verified input hashes and the probe's executing code hash.

| Input | SHA-256 |
| --- | --- |
| Frozen descriptor, producer Git bytes | `639919f1a41ae89abcbb000d000f21ed815f01c41d20ba7abfe77813c0c4e4e0` |
| Frozen descriptor, canonical JSON | `6a734ad39a4118c799b2bcf0a7c9aa6ab534c2aeada9fcefffef0e00c77a836c` |
| P126 supplier STEP | `a6aee577dab9c66c5f679ad6f324bc2c45dc0b6d53e6f80dd59b7176f5d505b9` |
| Producer Boolean helper | `ac6921e3e540862207f0e4df64b48b113e4db5aa8a57a12db8807be0fff0e62b` |
| Producer routing helper | `1808e4ee1e384dde9d1dcf8fda50d452c8fe2518a8480900aa4f81a8455553dc` |
| Producer guide and tack helper | `e642405e831508ee67bc2ad961d85daad109e03d9387236c4644de0eb7c6ce6c` |
| Producer system CAD helpers | `449753f98e930d96d2990e71280525e4e12278bdc9d803402c8fbfca9781df83` |
| Producer panel pose helper | `d8356e77e979f89f2abbc0a16b705ed78e5e9b1f5f4329b07be86558d2b78807` |
| Packet runtime | `f65582e0dcd027c1f98ffd597db8e346323d01063d02659c55f0cfc451fdc033` |
| Packet design | `9fa98b2ddb1a23d902db9586552d776d8ca4072fb6f6261acdc574f2203a4d31` |
| Packet selected case | `c9ba2e5c2bf99d5c521ea6fac005f81ecd91c8cc2c27996963c9a39079e56a0d` |
| Packet assembly STEP, compressed | `934c477b6d8e389f20c53a34e833232520a261c5cc9b72c8fcc90369a52d3599` |
| Packet roof STEP, compressed | `7b2f542e99228a7e4c8c413fcd9095df897f354637c98cd21a99046a9e0279d9` |
| Prepared probe | `cbb0fb81813011d3533d403906c2034fb65efe556b192ca8ac7589a25847bd23` |
| Prepared pure tests | `50ca273e6a233d5c9fe8462b5d4eee083552325f8df5b0f929b12a9fd86d9404` |

## Flat output

| File | Payload |
| --- | --- |
| `inputs.json`, `manifest.json` | Verified hashes, executing package and platform metadata, thread variables, pair and witness thresholds. The final manifest adds hashes verified during replay and captures a fatal error if execution raised one. |
| `controls.json` | Analytic disjoint, face-touching and positive controls at 5e-7 and 2e-6 mm³. Each stores the measured value or null, expected volume, agreement and full native observations. |
| `persistent-jacket.json` | `harness/cut-118[3] × tack/cut-118-2[0]`. Invalid in both recorded populations. |
| `persistent-parent.json` | `frame/deck-2[0] × tack/cut-156-0[0]`. Invalid in both recorded populations. |
| `two-sector-parent.json` | `J1524/J1524-tray[0] × tack/cut-023-2[0]`. Invalid in recorded original, zero in recorded STEP. |
| `recorded-own-jacket-control.json` | `harness/cut-023[6] × tack/cut-023-2[0]`. Recorded zero in both populations. An empty replay result at this unknown current representation still yields null. |
| `panel-source.json` or `panel-source-error.json` | Supplier and posed per-occurrence properties, orientations and cumulative locations, traversal associations, retained names, junction trace and source/pose child membership. |
| `panel-coupons.json`, `posed-panel.step`, `posed-junction.step` | Fresh coupon hashes, reimport inventory, residual grids and exact correspondence. |
| `units-roof-replay.json`, `assembly-replay.json` | Original gzip hash, uncompressed STEP hash and size, textual definitions and named products, native counts and labels, panel occurrence inventory, candidate edges, all residuals, one-to-one assignment and recorded extra-property cross-check. |
| `units-roof.step.gz`, `assembly.step.gz` | Exact original compressed STEP blobs copied from the verified packet. Import uses an owned temporary directory beside the artifact directory. The decompressed working file is removed when import returns or raises. |

Each interface JSON includes the recorded pair arguments and outcomes. The probe records source ownership and reconstruction, the 1e-7 mm³ source jacket or guide witness, the full operands before and after query, raw dimensionality and validity, per-subshape BRepCheck status, raw tolerances and surface/seam evidence where available. Variants include installed coordinates, independently verified deep copies, reversible pair-local locations, and the exact auxiliary padded window for printed parents. The exchange path requires a unique strict counterpart under each named STEP scene node before it can run the same diagnostic and the two single-operand swaps.

## Remaining interface uncertainties

The producer's full parent construction is available through `local_parent` and the original location verification. A window failure is recorded with its raw result and the separate full-parent diagnostic. The packet records aggregate window-path counts and does not establish which historical pair used the window or fell back. The new diagnostic measures both paths independently.

A binding may expose fewer BRepCheck statuses or lower-level names than requested. These fields retain explicit errors or empty name evidence. The panel dossier correlates native supplier child 32 with its actual labeled occurrence when the STEP reader exposes one, and connects its independently traced posed solid to the serialized/imported candidate graph by unchanged properties. The product name `JBox - 30 mm` is present in the frozen source text. A unique native identity tie to that label still requires the hosted observation. The assembly contains 4,617 solid declarations and the roof contains 107. Those counts were checked from the exact text locally. Candidate existence, raw validity and any changed geometry under native replay remain unmeasured until hosted execution.

## Local verification

```sh
/private/tmp/electrical-audit-venv/bin/python -B -m unittest discover -s tests \
  -p test_mechanical_r2_interface_probe.py
GIT_NO_LAZY_FETCH=1 /private/tmp/electrical-audit-venv/bin/python -B \
  -m experiments.mechanical_r2_interface_probe \
  --git /Library/Developer/CommandLineTools/usr/bin/git --verify-inputs-only
```

Ten pure tests passed and both files compiled. The input-only check verified 29 exact blob payloads and checkout identity for the reused source. Tests cover a greedy-order trap, separate and shared identical occurrences, strict thresholds, invalid measurements, copy identity, altered blobs and exact ownership and query order. The parent-index guard failed before its implementation and passed after it. The transport test verifies flat gzip retention, both hashes and decompressed size, create-only behavior, and cleanup after an import exception. Native CAD remains for hosted review and execution.
