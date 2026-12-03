# Pi wake supervisor: host contract and proposed interfaces

This source implements experiment A's deterministic host model. It is not firmware, a qualified switch circuit or physical hardware acceptance. The integration owner registers and records stage039 and owns the combined one-pack energy ledger in C.

## Reused evidence and values

| Value or rule | Basis | Classification and range |
| --- | --- | --- |
| Pi boot 6 W for 30 s | [035 power allocation](../configs/afton72/power-budget.json), [planned002](../research/notebooks/pi-lifecycle-002.md) | Assumed timing/power; prior exploration 4–8 W, no measured boot timing |
| Bounded useful work 4 W for 30 s | [035 inclusive Pi/camera/SD/Pi-WiFi branch](../configs/afton72/power-budget.json), [planned005](../research/notebooks/edge-cloud-hybrid-005.md) | Assumed representative observation/process/upload task; 2–6 W sensitivity; no ML evaluation |
| Shutdown 6 W for 5 s | [015 reserve protocol](../configs/solar/power-protocol.json), [038 mission protocol](../configs/afton72/mission.json) | Conservative assumed shutdown load; actual acknowledgement/current unmeasured |
| Compute efficiency 0.85, storage discharge 0.92 | [035](../configs/afton72/power-budget.json), [038](../configs/afton72/mission.json) | Assumed; compute prior range0.75–0.95; no converter or battery calibration |
| Switching loss 0.002 Wh/session | Explicit new model allocation | Assumed, not device data; replace with rail-ramp/current measurement |
| Boot timeout45 s; shutdown timeout15 s; heartbeat timeout10 s | Explicit local contract derived from planned002 | Assumed bounded fault handling; default cooldown300 s and at most3 attempts/consecutive failed sessions |
| Fixed control reserve in actual Wh | C's computed48-hour waiting/safety budget | C must pass `Policy(control_reserve_wh=...)`; the0.2Wh class default is a small synthetic unit fixture, not the21-day mission reserve |
| Non-Pi session draw | C's complete controller/carrier/radio/ESC budget | C passes `session_other_w`; default0 means excluded, never evidence of a free controller |
| Radio polling | Timer wake every300 s,2 s successful poll, extra5 s failed reconnect, assumed30 s transport latency | Whole-board awake/sleep allocations inherited from035; failed polls still consume energy; no sleeping-radio instant cloud wake |

`nominal_session_energy_wh()` returns0.109843137Wh at the DC bus for the Pi branch only: `(6*30+4*30+6*5)/3600/0.85 +0.002`. No camera or radio term is added again to the inclusive4W useful-work branch. The fault-bounded branch allowance uses45s boot and15s shutdown. Admission adds C's non-Pi active draw, applies the declared25% margin and storage discharge efficiency, then protects C's fixed control reserve. Forecast sunlight is not stored energy and is never credited to admission. An optional positive net-recharge estimate affects only the reported wait estimate.

## Lifecycle and local authority

The normal command sequence is `off → requested → booting → ready → working → shutdown → isolated`. READY, heartbeat, useful-work completion and shutdown-complete are independent signals. `power_isolated` after acknowledgement records a clean modeled shutdown; a timeout cut remains `forced_cut_shutdown_timeout` and never counts as a completed useful task. Missing switch feedback invokes a declared ideal switch; explicit stuck-on feedback yields a latched fault. A reset while Pi power is detected requests shutdown instead of presuming OFF.

The local supervisor owns Pi supply enable and motor permission. Admission checks actual available shared-pack Wh, qualified reserve condition and local inhibit. Those conditions are checked again immediately before enabling the branch. Energy loss during a session initiates shutdown before consuming the protected control reserve plus bounded shutdown allowance. Protection inhibition overrides cloud or Pi requests. `motor_permission` requires local readiness, fresh GNSS, fresh observations, a capable drive and no local inhibit; no request packet can command actuators directly.

Requests contain an immutable ID, source issue/expiry times, source, bounded purpose and (for cloud) actual poll receive time. Repeated IDs are idempotent; a changed payload reusing an ID is conflicting. Stale/future/unpolled requests are rejected. Failed sessions require cooldown; per-ID and consecutive failure limits prevent request-ID rotation from bypassing three-attempt lockout. Snapshot/restore retains active request, identity ledger, retries, cooldown, last observation and fault status across waiting intervals. It never creates a battery state.

## Trigger and progress interpretation

`due_requests` offers daylight periodic observations, stale observation/plan requests and unexplained insufficient-progress diagnosis. It returns requests, not power permission. Fixed slot/data timestamps prevent repeated evaluation from extending the same deadline. Local periodic fallback needs no connectivity. Cloud poll requests are usable only at an eligible timed poll after the declared latency; their incremental energy replaces controller sleep consumption for the active interval. C must account baseline sleep plus this increment once, or actual awake states once.

`classify_progress` uses a declared60s window,0.5m progress requirement,5s maximum GNSS age and sum of endpoint position-error bounds. It distinguishes intentional waiting, stale fixes, uncertain displacement, confident rollback, known stall/slip, known insufficient propulsion, progress and unexplained insufficient progress. Only the final unexplained category recommends a diagnostic Pi task. A wake is not a remedy for known mechanics. Samples do not substitute for surveyed uncertainty or measured GNSS performance.

## Proposed external-switch/supervisor architecture

One main battery feeds separately accounted control and switched-compute rails. A protected, independently powered controller/watchdog commands a high-side compute switch or latch. Separate READY/heartbeat/shutdown-complete return signals pass through off-domain isolation/buffers; they must not back-power an isolated Pi. Supply feedback verifies the switch actually opened. Motor permission uses a local fail-closed output independent of cloud and Pi health. A shutdown-reserve power path supports orderly shutdown on main-source failure; stage015's capacitor voltage/transient guard and unresolved startup bias remain prerequisites, separate from this energy admission calculation.

No switch, regulator or controller alternative is selected from chip sleep-current specifications. Circuit work must qualify complete-board currents, power-up/reset default levels, switch current/ramp/thermal behavior, reverse/back-power paths, completion glitches, discharge/bleed, watchdog independence, reserve cold start, aged reserve voltage and actual OS shutdown acknowledgement. The controller's board/GNSS/antenna/radio consumption, powered holding and local timer/reconnection cost remain in C throughout waiting.

## Recording and verification

Run unit tests with `python -m unittest tests.test_pi_wake_control -v`. `run_fault_suite(policy)` is a pure producer of case inputs and raw decision logs; invoke it only through the integration owner's frozen-source experiment recorder. It writes no files itself. Contract success distinguishes modeled fault handling from useful-task success and from physical acceptance. Record exact source/runtime/hashes and retain all fault outcomes. The final notebook, figure, actual screenshot and research graph are integration-owner responsibilities.
