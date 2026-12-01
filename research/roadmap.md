# Evidence-led build plan

The active controller-centered series is registered in [controller-program.json](controller-program.json).
EXP-001 has executed eight host command-state scenarios with raw traces; it does
not exercise firmware, Wi-Fi, electrical outputs or physical braking. Take
EXP-002 (external Pi lifecycle) and EXP-003 (direct GNSS workbench) next, then
capture options, local/offboard/hybrid processing, fresh-observation integration,
power/interface layout and an evidence-linked integration decision. Those new
follow-up protocols are planned, not executed. The broader physical measurement
tracks below remain visible and acquire new run IDs when actually performed.

| Stage | Prior evidence | Completion evidence |
| --- | --- | --- |
| `measure-platform` | Mechanics sensitivity | Actual chassis revision, geometry, mass/CG, payload and route measurements with units/uncertainty |
| `bench-drive-stop` | Drive/navigation and electrical transients | Recorded motor/servo/ESC response, neutral/brake behavior and independent stop/rollback trials |
| `measure-energy-solar` | Battery/compute models and coupled replay | Measured usable capacity, current profiles, transitions and route irradiance; reconciled energy ledger |
| `evaluate-perception` | Research foundation | Versioned rover-height images/labels, session-separated evaluation and declared metrics |
| `survey-wireless` | GNSS/noise and command-freshness models | Exact antenna/radio/firmware, surveyed checkpoints, logs, error/dropout distributions |
| `supervised-route-trial` | All five measurement stages | Preregistered navigation/stop criteria, bounded supervised procedure and complete raw outcomes |

These are planned stages. Instrument/tool versions, actual hardware revisions and
quantitative acceptance thresholds are recorded before each is executed. Follow
the registry's `prerequisite_for` arrows; independent measurement tracks can be
prepared separately. A new run gets a new ID, even when it revisits an old question.
