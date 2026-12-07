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

Planned only. No059native run, numerical observations, result figure or actual screenshot exists. The scaffold planned procedure diagram is not result evidence.

## Failures and exclusions

[058](mechanical-interface-probe-058.md) timed out with failed inspector controls and partial outputs. This successor excludes integrated CAD, STEP replay, component selection, load study and fit/manufacturing acceptance. It changes no tolerance or resource limit.

## Interpretation

Passing would establish a narrowly verified diagnostic prerequisite. It cannot validate rover fit or physical build quality.

## Limitations

Analytic geometry is not the full imported assembly. Actual execution capacity and runtime remain unverified until the new hosted handle completes. Visual evidence and independent review remain required before terminal publication.

## Next steps

Finish test-first entrypoint/controller preparation, review and frozen source validation. Submit once after preregistration passes; inspect the same handle and retain raw evidence. Plan separately timed panel/STEP/pair units only after controlled geometry succeeds.
