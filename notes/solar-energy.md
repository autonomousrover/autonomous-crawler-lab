# Solar energy and duty-cycle experiment

Stage `solar-energy-016` executed all127 preregistered cases on2026-12-02 after registration commit `2452f284deb488ef27f17609d10505569e73e054`. Eleven synthetic limiting/conservation tests passed after observing the missing implementation and moving-load override failures. These are model results with assumed loads, not measured vehicle performance.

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


## Executed results

The run completed at2026-12-02T20:19:16.758053+00:00 with Python3.11.15, NumPy2.4.6 and Matplotlib3.11.2. The actual source/input/output identities, start/end times, command and package/platform versions are retained in [manifest.json](../results/solar-energy/manifest.json). The environment emitted nonfatal font-cache warnings before rendering; the command exited0 and the resulting figure was visually inspected. No source or protocol changed after registration.

**Eighteen of127 schedules had no modeled unmet demand over24hours;109 retained failures.** These cases are a sensitivity grid, not weighted probabilities. Only8 of the18 complete schedules ended with combined battery-plus-reserve energy at least as high as they started; several are deliberately repeated charge-profile comparisons. Ending with no unmet demand is therefore weaker than daily replenishment. Every awake-overnight case exhausted available energy. No-panel cases all ran short. All365,760 recorded timesteps satisfied battery1.11–5.55Wh and reserve0–0.04375Wh bounds. The largest absolute raw-source energy-ledger residual was7.958078640513122e-13Wh, below the preregistered1e-8Wh criterion. All131 artifact hashes in the manifest were independently verified after the run.

For the low-duty comparison below, the proposed controller sleeps overnight, daytime motion uses6W at2%duty, Pi remains off, peak synthetic irradiance is800W/m² and orientation/temperature factors are0.85/0.92. Requested main load is5.3928Wh per24hours.

| Panel/case | Raw solar Wh | First unmet demand, hours after midnight | Unmet Wh | Final battery Wh |
|---|---:|---:|---:|---:|
| No panel |0|11.5167|2.87446|1.11000|
| P126, hypothetical charging |10.56210|None|numerical zero|4.78149|
| P105, hypothetical charging |23.80058|None|numerical zero|5.02541|
| P126, OEM-unknown charging inhibited |10.56210|None|numerical zero|1.73451|
| P105, OEM-unknown charging inhibited |23.80058|None|numerical zero|2.57200|

The inhibited cases can use sunlight directly while keeping battery charging disabled, so they complete this one-day low-duty schedule by spending initial stored energy. Their lower final charge does not support repeated-day autonomy. The hypothetical0.15A and0.375A caps produce identical final states in this low-duty comparison because load availability/capacity curtailment dominate; this does not establish interchangeable charger settings or safe pack charge current.

At10% daytime motion,20W moving demand and periodic Pi operation, requested main energy is35.51533Wh. P126 first records unmet demand at6.75h and accumulates25.97425Wh unmet; P105 first records it at6.76667h and accumulates17.67564Wh unmet. More solar postpones or reduces an energy deficit, but neither small panel supports that declared schedule.

In the complete low-duty cases the reserve receives0.1397167Wh in total: its initial charge plus repeated replenishment of explicit leakage/balance demand. Final stored reserve energy is0.04375Wh; that energy was paid for by the sources. Initial empty-bank readiness and detailed5-second shutdown voltage/current behavior remain the separate power-path study's responsibility.

The actual raw traces are127 `.csv.gz` files under `results/solar-energy/`. The [comparison figure](../results/solar-energy/energy-comparison.png) plots stored SOC and cumulative unmet demand; the [offline interactive viewer](../results/solar-energy/index.html) selects every recorded case and displays actual trace samples. It is a replay, not another experiment. A separate browser screenshot/capture metadata remains a publication gate assigned to the visual/integration owner.

These outcomes support investigation of coordinated sleep, short motion duty and solar recharge scheduling. They do not calibrate the loads to the full-weight physics experiment, prove repeated operation through seasonal weather/shade, qualify the charger/BMS or authorize unattended charging of the OEM hobby pack.
