# Pinned native shape inspection and analytic controls

## Question

Can the corrected inspector evaluate a real box, periodic-cylinder seam, and all four analytic Common controls in the exact pinned runtime before any STEP or source assembly reconstruction?

## Hypothesis

The OCP8 Face/Edge downcasts will allow valid surface and seam observations. All controls must agree with exact expected volumes within1e-9mm³; disagreement or unevaluable geometry is a failed prerequisite, never final fit acceptance.

## Inputs and assumptions

Only committed inspector/control code, its dedicated tests and cad-requirements-lock are inputs. Intended Python3.11.15/build123d0.13.0/OCP8.0.1.1.0 match058. No packet STEP, supplier model or full producer reconstruction is needed. Units aremm andmm³. Pairgate1e-6mm³ and witnessgate1e-7mm³ remain unchanged. No component or single3500mAh standard2S pack change.

## Procedure

Freeze reviewed source and controls-only entrypoint after actual RED/GREEN. Use a new one-shot request, verified absent branch/history and exact request-only parent. Existing hosted pipeline must perform fresh v0.8.0 defaultsharedstate check and locked run on Ubuntu24 with the unchanged720s/4GiBRSS/1.5GiBscratch/6GiBdisk/2GiBRAM policy. Record actual runtime/lock/source hashes and phase start/end/progress. Inspect six planar box faces and periodic-cylinder seam, then expected0disjoint/0touching/5e-7belowgate/2e-6abovegate Common. Preserve raw reports before validation; nonfinite/null/invalid/mutated or mismatched results stop with nonzero exit. No STEP/import/interface work follows automatically. Keep output fresh/create-only and preserve failures and manifest.

## Observations and raw results

[Attempt01/run47772457331](https://github.com/pwdel/autonomous-crawler-lab/actions/runs/47772457331), job146471829990, marker24059d20737381e0e4661c0008c2c51d90b8e638 on parent33dfa98ec3b55f38603d3b8cf127efaec73ac157 verified the private Python3.11.15 runtime, all58CAD lock pins, source hashes and one-thread environment. The box six-plane and cylinder seam prerequisites passed. Touching returned0, positive-below-gate4.99999999999575e-7mm³ and positive-above-gate1.9999999999997797e-6mm³, each within1e-9mm³ and with stable recorded operands.

Disjoint had a valid empty raw Common, but both operand fingerprints changed and accepted volume remained **null**. All other recorded before/after inspection fields were equal. The missing exact serialized bytes and independent full state flags prevent attributing this to harmless initialization, observer effects or meaningful mutation. The strict check correctly failed the prerequisite and no STEP/assembly work followed. Execution exited1 after2.93seconds without resource stop; retained terminal RSS458223616B is not a peak measurement.

[Complete raw reports and provider archives](../evidence/mechanical-native-controls-059/attempt01/hosted-provenance.json) preserve every output hash. Summary controls.json was omitted by the unchanged1MiBper-file copy cap, then acquired from the complete1,669,522Bstage ZIP under a small-download cap; all four output hashes verified. No final result figure or actual screenshot exists yet. The record remains open solely for failure visual audit; the execution is terminal and must never rerun.

## Failures and exclusions

[058](mechanical-interface-probe-058.md) timed out with failed inspector controls and partial outputs. This successor excludes integrated CAD, STEP replay, component selection, load study and fit/manufacturing acceptance. It changes no tolerance or resource limit.

## Interpretation

Passing would establish a narrowly verified diagnostic prerequisite. It cannot validate rover fit or physical build quality.

## Limitations

Analytic geometry is not the full imported assembly. Actual execution capacity and runtime remain unverified until the new hosted handle completes. Visual evidence and independent review remain required before terminal publication.

## Next steps

Preserve attempt01 and the strict failed disjoint result. The separate [060attribution study](mechanical-operand-state-localization-060.md) must record exact bytes, independent flags and controlled observer/query boundaries on the same operands before any proposed correction. No baseline warm-up or copy substitution is accepted without evidence. STEP/pair/integrated work stays gated.
