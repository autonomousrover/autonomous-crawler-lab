# Bounded ESP32-supervised Pi wake and isolation

## Question
Can a local low-power controller admit useful Pi tasks and isolate power without letting stale cloud messages, boot loops or missing acknowledgements override local authority?

## Hypothesis
Preregistered in [the study design](../../docs/plans/2026-12-03-pi-wake-battery.md). Every admitted session must reserve actual stored energy for bounded work, a timeout-bounded fault and shutdown plus48h control/recovery. Expected synthetic fault outcomes must be retained as faults; only normal acknowledged useful work is success. No future harvest counts as energy already stored.

## Inputs and assumptions
Read [complete discovery/consumer accounting](../sources/pi-wake-battery/input-audit.md), [protocol](../../configs/pi-wake-battery/protocol.json) and [proposed interface](../../notes/pi_wake_control.md). No new measured values. Nominal Pi branch:6W×30s boot,4W×30s inclusive camera/process/upload,6W×5s shutdown;85% conversion and0.002Wh event allowance. Camera/SD/Wi-Fi are inclusive, never additive. Boot45s/shutdown15s timeouts enlarge admission energy; margin1.25 and92% pack discharge efficiency are assumptions. Fixed48h recovery energy includes whole-board sleep, scheduled timer polls and cap maintenance, rather than a percentage of each new battery.

ESP32 chip-only sleep specifications do not establish DevKit/whole-board draw. Retain assumed0.03W sleep,0.316W coordinated controller/GNSS and0.916W polling groups; active antenna, radio and board losses are included. The unpowered radio cannot receive an instantaneous cloud request. Timer polls, reconnect attempts, delivery latency and expired packets are explicitly represented and charged once in the combined model.

## Procedure
Run `python -m experiments.pi_battery_mission --output results/pi-wake-battery` at the producing source pinned by [A manifest](../../results/pi-wake-control/manifest.json). A runs the pure shared admission/supervisor contract; C integrates its own fault-free plant phases using that same admission function. C periodic service is not an end-to-end diagnostic/GNSS fault simulation. Runtime Python3.15.2; exact numerical dependency versions are in the manifest. The planned002/005/006/007 tracks remain planned protocols; this new execution has stable ID039.

## Observations and raw results
All16 retained [synthetic fault/normal records](../../results/pi-wake-control/faults.json) meet their declared host contract. Exactly one, normal acknowledged work, completes a useful task. Boot-never-ready, missing heartbeat, hung shutdown, stuck switch, startup signal glitch, local inhibit, lost energy, stale/unpolled cloud, duplicate/conflicting requests, unqualified reserve and controller reset remain distinct raw outcomes. A forced timeout cut is never labeled a clean shutdown.

[Progress/request and poll demonstrations](../../results/pi-wake-control/triggers-and-polls.json) retain intentional waiting, stale GNSS, endpoint uncertainty, rollback, stall/slip, insufficient propulsion, progress and unexplained insufficient progress. A60s window uses the sum of endpoint uncertainty bounds;0.1m errors are an explicitly optimistic sensitivity, while3m uncertainty remains ambiguous. Known mechanical failures do not request a magical compute recovery. Freshness/periodic requests remain a deterministic local fallback.

## Failures and exclusions
Fault containment passes do not mean the task succeeded. None of the16 records is excluded. A stuck-on feedback latches fault, missing heartbeat/ready triggers bounded shutdown, and a controller reset with live Pi feedback requests shutdown. Unit regressions additionally retain finite retry/cooldown, snapshot persistence, changed local energy/inhibit between request and boot, stale/future/idempotent messages and no cloud actuator authority. No flashed firmware, radio, switch or physical shutdown was tested.

## Interpretation
Use one shared pack feeding an always-on protected control rail and a separately switched Pi rail. The ESP32 owns motor permission and switch admission; cloud packets carry purpose/ID/issue/expiry, never raw power or actuator authority. Signals are REQUEST/READY/HEARTBEAT/SHUTDOWN_ACK plus independent switch power feedback. Normal main-powered shutdown waits for an acknowledgement; the retained20F bank is a separately qualified backup. A timeout can force isolation only as a recorded integrity fault, with bounded retry/cooldown. Cloud advice can defer work but cannot create stored Wh or waive local protection/freshness checks.

## Limitations
This is a deterministic host contract and proposed interface, not a circuit, firmware timing guarantee or qualified motor stop. Exact board current, RF latency, switch leakage/backfeed/inrush, GPIO/off-domain behavior, watchdog and power feedback, battery voltage/sag/protection and reserve cold-start bias remain unresolved. The carrier is connector/interface CAD and is not validated power protection. Chip-only microcontroller data does not justify a new whole-board power assumption.

## Next steps
Bench-log actual boot/work/upload/shutdown energy and acknowledgement timing; validate external switch isolation, backfeed and stuck-on detection; qualify reserve startup and worst-case shutdown; measure whole-board timer wake/GNSS/reconnect sleep currents. Then implement the locally authoritative interface with independent motor-stop and unpowered-hold tests. See040/041/042 for capacity, policy interaction and service-priority consequences.
