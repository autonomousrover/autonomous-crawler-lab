# Solar energy and duty-cycle experiment

Stage `solar-energy-016` is prepared for registration. The 127 preregistered cases have **not executed**. Eleven synthetic limiting/conservation tests pass after observing the missing implementation and moving-load override failures. This report will receive actual outcomes only after the integration owner commits the protocol and source.

## Question and method

Can the manufacturer-sized P126 or P105 panel replenish a finite 2S 750mAh pack while paying for motion, the ESP32/GNSS/radio schedule, externally switched Pi transitions, conversion losses and a separate charged shutdown reserve? Outcomes concern the declared numerical model; no physical battery charging, motor, solar panel or computer is operated.

The explicit protocol is [energy-protocol.json](../configs/solar/energy-protocol.json); implementation is [solar_energy.py](../experiments/solar_energy.py). P126 expected STC power is 2.21W and P105 is 4.98W from their frozen August2026 manufacturer datasheets. The Redcat pack is 7.4V ×0.75Ah =5.55Wh nominal; usable capacity, charging current/voltage/temperature limits and discharge losses remain unmeasured. The physically actionable OEM-unknown baseline inhibits battery charging. Hypothetical 0.15A and 0.375A caps are exploratory inputs, never pack permissions. A constant8.4V multiplier bounds charging power from above and can overstate replenishment at lower pack voltage. It is an optimistic energy bound, not a CC/CV or cell-voltage model.

Each 30-second step pays the primary loads first, then charges the isolated reserve, then charges the battery from remaining solar within charge/capacity limits. Source conversion, output conversion, battery charge/discharge and reserve leakage losses remain explicit. The ledger is:

`initial battery + initial reserve + raw solar = final battery + final reserve + served load + curtailment + losses`.

Unmet main demand remains in every raw trace. It is not subtracted from a source that no longer has energy. Battery reserve is a20% scheduling assumption; it does not establish valid cell cutoff thresholds. The separate12.6F reserve starts empty, has full stored energy0.04375Wh at5V, charges at an assumed1.25W bus limit and incurs0.004W assumed leakage/balance overhead. It is reserved for shutdown, so this daily model never uses it to keep driving after pack depletion. Detailed capacitor ESR, converter current limits and shutdown timing belong to the separate power-path experiment.

## Preregistered sensitivities

The main108-case grid compares no panel/P126/P105, synthetic peak irradiance100/400/800W/m², coordinated night sleep versus awake controller,2/10/30% daytime motion, and Pi off versus900-second periodic boot/run/shutdown cycles. Daylight is an assumed06:00–18:00 sine profile; orientation0.85 and thermal0.92 are explicit additional factors. This is not local weather, route shade or measured panel temperature. Night sleep requires proposed coordination that switches GNSS/radio/Pi off; the0.03W night load and0.25W daytime controller are uncalibrated alternatives to0.85W awake loads.

Nineteen additional cases compare charge caps/OEM inhibition, cold/hot charging inhibition,12/20W moving-load stress and poorer orientation. The default6W moving demand and motion duties are sensitivity assumptions independent of loaded-crawler physics. Each moving interval is integrated by exact pulse overlap so a12-second burst is not lost inside the30-second timestep. Pi transitions also integrate boot6W×30s, run4W×90s and shutdown3W×10s explicitly. Finite battery storage may cause unmet demand before a later sunny interval replenishes it; final SOC alone is not the acceptance result.

## Execution and acceptance

The runner verifies a full preregistration commit contains identical model/tests/protocol, the registered stage ID and exact frozen manufacturer source hashes before executing any registered case. Acceptance requires absolute energy-ledger residual below1e-8Wh and finite storage; an energy-shortfall case is a retained experimental outcome rather than a software failure. All physical validation fields remain false.

After the registration commit, reproduce with:

```sh
/private/tmp/crawler-execution-venv/bin/python -m unittest tests.test_solar_energy -v
MPLCONFIGDIR=/private/tmp/crawler-solar-mpl /private/tmp/crawler-execution-venv/bin/python -m experiments.solar_energy --registered-commit FULL_REGISTRATION_COMMIT --output results/solar-energy
```

Expected artifacts are compressed per-case raw CSVs, exact inputs, summary, a plotted comparison, standalone offline HTML replay and a manifest with actual UTC times, commits, exact Python/NumPy/Matplotlib versions and SHA-256 source/input/artifact hashes. The HTML consumes actual recorded traces and never re-executes the simulation. A separate actual browser screenshot with capture provenance remains required before publication and will be owned by the integration/visual recorder.
