# Bounded native interface and STEP correspondence probe

## Question

For the failed 056 rover assembly, which of the four recorded tack-to-owner interfaces reproduce invalid or measurable Common results in bounded source and STEP replay, and can strict occurrence matching explain the panel correspondence discrepancy?

## Hypothesis

The three recorded adverse interfaces may distinguish a source-local query failure, a representation or operand-order effect, and a valid geometric intersection. The recorded own-jacket control should remain measurable without operand mutation. The panel investigation can establish a source-derived junction row only if native identity and strict occurrence matching support a unique correspondence. The historical STEP junction can remain unresolved. Any of these predictions can fail.

The four analytic box controls must agree with their expected Common volumes within 1e-9 mm³ absolute tolerance and classify consistently against the existing 1e-6 mm³ pair threshold. Their expected volumes are 0 for disjoint, 0 for touching, 5e-7 mm³ below the pair threshold, and 2e-6 mm³ above it. The separate guide and jacket witness threshold stays 1e-7 mm³. An interface result contributes a numerical observation only with valid topology, unchanged operands and finite nonnegative volume bounded by the operand cap under the frozen method. A null or invalid result stays unresolved. An analytically known empty control is the basis for accepting zero.

## Inputs and assumptions

Frozen dispatch source is `73774f503c4f8165aaf42ee2943b4efde32cb312`. Original native producer is `ec3613b07d71b56f0af1f5e352ff44840919b4ca` and the immutable `results/mechanical-r2/056-run-01` packet is at `3c6a9e56c2b2158010849db401d04a96ad3782e5`. The 30 pinned payloads comprise 22 experiment sources, the original descriptor, the supplier panel STEP, and six packet payloads. The descriptor SHA-256 is `639919f1a41ae89abcbb000d000f21ed815f01c41d20ba7abfe77813c0c4e4e0`. Packet `runtime.json` SHA-256 is `f65582e0dcd027c1f98ffd597db8e346323d01063d02659c55f0cfc451fdc033`. The [reviewed diagnostic preparation](../evidence/mechanical-interface-corrections-057/dispatch-preparation/reviewed-preparation.json), [method and provenance review](../evidence/mechanical-interface-corrections-057/dispatch-preparation/interface-review.md) and [reviewed hosted correction](../evidence/mechanical-interface-corrections-057/hosted-correction-preparation/reviewed-source.json) identify the source and toolchain. The original [056 notebook](mechanical-checkpointed-system-056.md) identifies the modeled components. The single standard 2S GEA352S60X6GT 3500 mAh pack selection is unchanged.

The model uses mm and mm³, no random seed, and historical 056 supplier and mounted-geometry assumptions. The panel supplier STEP is a model input. No new component selection, hardware measurement or physical test is planned.

## Procedure

1. After registration, verify the frozen parent and first-push conditions in `configs/dispatch/README.md`. The only trigger is an exact create-only push for `dispatch/mechanical-r2/interface057-probe02` with a request-only marker on the frozen dispatch source. The workflow runs `bash tools/dispatch-mechanical-r2/select_hosted_python.sh` from the checkout root on GitHub-hosted Ubuntu 24.04 x86_64. The coordinator applies fresh Research Workflow v0.8.0 check and locked run to input hydration, install and native execution with the exact mode policy and default shared state. Capacity is determined on that runner.
2. The input phase runs `python -B -m experiments.mechanical_r2_interface_probe --verify-inputs-only` against the original producer and packet. The native phase runs `python -B -m experiments.mechanical_r2_interface_probe --output NEW_DIRECTORY` under the selected venv and verified mapped libpython. Intended Python is 3.11.15, build123d 0.13.0, cadquery-ocp-novtk 8.0.1.1.0, NumPy 2.4.6 and SciPy 1.17.1, with OMP/OpenBLAS/MKL threads set to 1. The committed CAD lock controls all packages. Actual versions, thread settings, host, run handle, admissions and terminal checkpoints come from hosted evidence.
3. Run the four analytic positive and empty controls. Compare four recorded interface observations: persistent jacket `harness/cut-118[3]` with `tack/cut-118-2[0]`; persistent parent `frame/deck-2[0]` with `tack/cut-156-0[0]`; two-sector parent `J1524/J1524-tray[0]` with `tack/cut-023-2[0]`; and the recorded own-jacket control `harness/cut-023[6]` with `tack/cut-023-2[0]`. Preserve recorded argument order, source/STEP variants, installed-frame and pair-local results, raw BRepCheck status and before/after operand properties. Record errors beside unaffected observations.
4. Compare supplier, posed and reimported panel occurrences, retaining multiplicity, raw identity, properties, candidate edges and unmatched rows. Require center-of-mass displacement strictly below 1e-4 mm, each bounding-corner displacement strictly below 0.002 mm, and volume agreement under the 1e-6 mm³ absolute and 2e-6 relative tolerances. A complete correspondence claim requires strict one-to-one assignment. A historical junction claim requires a unique supported identity. Keep historical correspondence unresolved where the aggregate packet or candidate ambiguity cannot identify the child.
5. Retain admissions, host/tool receipts, 30 input hashes, raw JSON and compressed STEP/coupons when emitted, with output hashes. An index of `diagnostic-completed` and `eligible_final_verdict: false` establishes a completed diagnostic delivery. Review all control and observation records before accepting an inference. Retain raw failures and partial outputs after denial or interruption.

## Observations and raw results

The first and only probe02 execution was [run47765513127](https://github.com/pwdel/autonomous-crawler-lab/actions/runs/47765513127), job146449663091, marker96facfa822eff2522355eacf63da7e77c171b26d on frozen73774f5. Input/install phases passed; all30input pins and actual Python3.11.15/build123d0.13.0/OCP8.0.1.1.0/NumPy2.4.6/SciPy1.17.1 verified. Execution was terminated at720seconds, exit-15, terminal groupRSS1,675,563,008B. It did not deliver the complete diagnostic or final manifest.

All four analytic controls retained `TopoDS.Face_s` AttributeError; their measured gross volumes are null. The inspector also used unsupported `TopoDS.Edge_s`. These are tool/API failures, not measured separation or overlap. The persistent-jacket report contains no accepted numerical volume. Three later pair reports are absent. Source/STEP panel tables and both imported inventories survived:107roof solids and4,617assembly solids, but strict panel correspondence remains27/28 with row26 unmatched; reconstructed occurrence identity does not establish historical child identity. Junction-only coupon STEP export failed. All original tolerances remain fixed.

Raw JSON and the original113,055B summary ZIP are preserved in [hosted-probe02](../evidence/mechanical-interface-probe-058/hosted-probe02/hosted-provenance.json), with member hashes. Full38,910,680B stage is still hosted artifact16035974089, SHA256a640d1fddcbbe22712b37fbd18598f7eb7031345657536a6b526283d7255189e; it was not downloaded locally. Original assembly/roof STEP copies are pinned source inputs. Durable preservation of generated coupon STEP before provider expiration remains pending. No final figure or actual screenshot exists; this research record stays open for failure-evidence/visual audit although the execution itself is terminal. No rerun is authorized by that metadata state.

## Failures and exclusions

The earlier `interface057-probe01` request stopped before native geometry when the runner cache lacked the pinned Python. Its [failure receipt](../evidence/mechanical-interface-corrections-057/hosted-probe-01/artifact-acquisition.json) is a prerequisite record. The 058 scope excludes new integrated rover CAD, new acceptance cases, changes to the tolerance gates or native corpus, browser capture, and Task 5 mass or load analysis. The separate capture04 replay belongs to the 056 visual record.

## Interpretation

The planned evidence can distinguish supported local failure mechanisms and narrow correction hypotheses for [integrated stage 057](mechanical-interface-corrections-057.md). Diagnostic completion alone leaves valid-overlap, strict STEP correspondence and integrated fit conclusions open.

## Limitations

These bounded reconstructions and recorded exchanges inherit the 056 model assumptions and available packet geometry. Incomplete source occurrence identity, ambiguous strict matches, failed controls or unevaluable queries limit the corresponding conclusion. No physical build, fit, service or load qualification follows from this work.

## Next steps

Preserve the failed02handle and all partial evidence. The separate [controls-only059](mechanical-native-controls-059.md) must verify the minimal OCP8 casts with real box/cylinder geometry and all analytic controls before any further STEP or interface reconstruction. Use separately checkpointed timed units after controls pass; do not relax the720second budget or replay02. Integrated057 and Task5 remain gated.
