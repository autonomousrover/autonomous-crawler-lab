# Switched Pi and shared-battery study: preregistered design and implementation

User authorization: the active goal supplies the design, A/B/C scope, research/publication and independent-review requirements. This record resolves routine numerical choices within that scope. Root is the sole registry/hierarchy/publication integration owner. Independent roles own supervisor code, manufacturer discovery and viewer files.

## Alternatives and design choice

A separate intelligence battery adds protection/charging/mass complexity and is outside the requested one-pack comparison. Compare old fixed 70/20% wake hysteresis with bounded sessions and bounded sessions gated by a declared short-horizon harvest forecast. The local ESP32 owns power and motor permission; cloud requests only arrive at paid timer polls. No replacement MCU is selected from chip-only sleep specifications. Use actual stored Wh for admission, with a fixed 48h control-recovery reserve. Future harvest can defer a task, never fund its admission.

B uses the retained mass allocation subtraction, complete 2S LiPo manufacturer candidates and explicit incremental adapter/mount allowance. Shared existing BMS/carrier mass remains counted once. Eighty percent nominal usable energy is an assumption; 60/100% sensitivities bracket it. No unsupported sag model or unattended charge authority. Keep the same assumed 0.15A/8.4V charging limit regardless of pack size.

C reuses unchanged route, quasi-static motor/traction and pvlib orientation modules. Persistent storage, shutdown bank, task deadlines, retry/cooldown and chainage span 21d. Normal shutdown is energy-budgeted; the retained shutdown-cap transient must qualify before waking. Background controller, poll/reconnect, GNSS/active antennas, carrier/protection, converter, ESC and reserve leak consume actual energy. Optimistic mechanical parking is explicit. Powered hold, failed parking, charge inhibited, low torque/traction and aged reserve are negative controls.

## Common service goals and hypotheses

One 30s inclusive camera/process/upload task every 30min of astronomical daylight; each deadline 30min after request. Request trace is common across policies. A separately demonstrates stale-plan, stale-observation and uncertain-progress request generation; C uses the common periodic-only request trace with ideal fresh GNSS, stale-plan motor inhibition and known mechanical-failure latching. Do not extrapolate C numerical service results to diagnostics under uncertain positioning. No requested movement while intentional waiting; stale GNSS inhibits motion; known traction/torque failure latches, not cured by Pi.

Selection gate: >=90% of requested daylight tasks complete within deadline, surveyed187.500098m route completes by21d, no unserved critical load, no shutdown-integrity or parking failure, and energy closure<1e-7Wh. These are declared service targets, not an existing product requirement or physical acceptance. Compare solar recovery separately: 48–72h waits must actually reach admission energy; depleted-controller operation is reported unavailable. Hypothesis: bounded Pi work substantially increases service availability and surplus drive energy; capacity helps bridging dark/low-harvest periods but adds mass and cannot repair a negative long-term harvest balance.

## Scenario bounds, units and fairness

Reference: reproduce original72h always_unshaded and duty_unshaded against retained038 summaries and phase totals before interpreting extension. Main horizon504h, historical start2022-09-07T00:00-05, P1262.21W, body-fixed panel orientation. Explicitly ideal unshaded clear sky, not actual woodland weather. Six real pack candidates including750mAh reference; nominalcapacity screen5.55/6.29/11.1/16.28/24.42/37Wh. Main grid:6packs×3policies×2courses×2initializations=72cases. Equal initial absolute usable energy3.552Wh; equal initial SOC80% exposes larger packs' extra stored energy. Actual Afton clamps at endpoint. Synthetic endurance repeats slope/orientation samples as a continuously rising invented course; no descent/teleport/energy reset and no claim of survey beyond endpoint.

At most24 targeted sensitivities on smallest model-selected finalist or reference: uniformshade80%, shade40%, days5–7at10%harvest then recovery, no charge, active2W holding, failedparking2mrollbackindicator, lowtorque/slip, aged12.6F reserve, capacity60/100%, larger glider, sleep/poll/load uncertainty. A few timestep checks (park120s (clipped to60s solar grid) vs30s and drive2vs1s), at most2finalists extended42d only if recovery remains ambiguous. All exclusions retained. Source energy accounts distinguish initial stored energy from subsequently captured solar; repeated-cycle diagnostics exclude first72h and first7d. SIunits plus Wh/h/m/g explicitly labeled.

## Implementation and verification order

1. Preregister039A/040B/041C and link planned predecessors; audit inputs/manufacturer documentation.
2. Red tests for mass subtraction, conservation, protected-energy admission, persistence, no teleport, service accounting and no-charge; implement new modules without changing historical model inputs.
3. Fault-test supervisor independently; screen candidates with Crr/efficiency/chassis/old-pack mass ranges, torque/traction separate. Commit code and source inputs before production execution.
4. Reproduce72h reference; execute bounded21d cases, raw per-step compressed traces, figures and exact manifests. Do not overwrite prior results. Record failed executions/reruns with new stable IDs if needed.
5. Independent scientific/code review; fix before claims and preserve fault outcomes. Viewer controls and actual screenshots of committed results with separate capture source/time/tool provenance.
6. Complete notebooks/graph/source ownership; validate/hash audit. Sync committed lab snapshot to docs, classify under systems without passing hardware gates, preserve outgoing homepage/history, publish reviewable PRs and exact-size checked deployment. Verify live output and history after deployment.

## Hardware decision boundary

No prototype can be selected for autonomous charging until actual pack CC/CV/temperature/protection, external switch isolation/backfeed/inrush/watchdog, shutdown/current profiles, unpowered slope hold, wheel torque/gearing/traction, whole-board sleep/poll and forest irradiance have been measured or qualified. Candidate manufacturer instructions govern charging. A model optimum is a bench shortlist.
