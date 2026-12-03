# Independent Afton feasibility evidence audit

Audit date: 2026-12-03. Read-only review of the completed numerical evidence; this audit creates no hardware acceptance. The only retained review file is this document.

## Scope and provenance

Reviewed stage038 source `6ce9839566661ba9ed9fd029541642db2207b677` and `results/afton72-v2/`. Compared all seven producing input hashes against `git show SOURCE:path`, independently of current HEAD, and verified all 67 recorded output hashes. No mismatches. The supplied inputs also matched working bytes at audit time.

The imported reserve transient is not separately listed in the mission input manifest. I additionally verified `experiments/solar_power.py` against the producing Git commit and current bytes; SHA-256 `36727e5fccfdf1be767f7239772e8b54d0f835f585d4f923fad10add8d0041d6`. The immutable source snapshot therefore supplies this dependency; add it explicitly to future manifests for easier auditing. This is a manifest-completeness improvement, not an unexplained producing-source mismatch.

Stage035 budget and stage036 route-energy manifests both identify source `86adbdb7a2379624304ca45366cc04ecbb07617b`: all4/6 input hashes match that Git snapshot and all2/4 output hashes match local evidence, respectively. Stage037 numerical outputs remain separately retained at `results/afton72/`; its execution-failure.txt correctly identifies the relative-Path manifest packaging error. It has no completed manifest and must remain labeled incomplete/failed packaging, rather than quietly treated as a completed producing package. Stage038 has its own output directory and complete manifest.

Producing versions in stage038: Python 3.15.2, NumPy 2.5.5, pandas 3.1.2, pvlib 0.16.1, SciPy 1.18.1, Matplotlib 3.11.2, h5py 3.16.0; macOS 26.6.2 arm64. Actual environment versions were checked through the committed manifest, not inferred from a lockfile.

## Numerical and state checks

Independently parsed **221,707 exact integration rows across all 21 cases** from `*-steps.csv.gz`. Every case ends at259200s (72h), every dt is positive, timestamps are contiguous, and state/compute-phase durations sum to the full horizon. Battery and useful-capacitor bounds hold at every row. Maximum independently calculated one-step energy residual: **1.25941e-15Wh**; maximum running cumulative residual: **4.01712e-12Wh**, matching reported tolerances.

Reconciled raw sums of solar input, served load, unserved load, conversion/leakage losses and spill with each summary. Recomputed battery charge/discharge transitions at every row. Each summary component sum reconciles with total served load within1e-9Wh. Tiny signed unserved values around1e-16Wh are floating-point roundoff, not physical negative demand.

No distance increase occurs in boot, shutdown, sleep, parked, stalled or slipping rows. Low-torque and low-traction cases retain their latched position through later recharge/restart cycles. The no-charge control has exactly0Wh battery charging and zero restarts, while direct PV consumption and capacitor refill remain permitted by its documented architecture assumption. Parking cases retain the declared2m rollback and prohibit further progress after failure.

Independently reconstructed the periodic awake clock for both duty cases:3,897/3,363 active rows have the expected boot30s, run90s, shutdown10s, off770s boundaries; no row crosses a scheduled phase boundary. Initial/global boot/shutdown and early mission stops correctly truncate phase blocks. State awake hours and Pi-powered hours are different quantities: Pi may be off while ESP-controlled motion or parked work remains awake.

The nominal parked/sleep step is at most30s, driving/transition step at most1s; half-step control uses15s/.5s. Sub-millisecond terminal steps are isolated route-station endpoints, not hours of fine-step stationary physics. The half-step case preserves completion and failure classification: completion changes by15s, final battery by0.0184927Wh (~0.59%), solar input by0.0000973Wh. Report these as numerical sensitivity, not exact event timing convergence beyond the chosen parked step.

| Case | Steps | Complete time after local midnight (h) | Awake (h) | Pi powered (h) | Distance (m) | Max cumulative residual (Wh) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `always_unshaded` | 10340 | 11.949299 | 3.498143 | 3.498143 | 187.500098 | 2.48e-12 |
| `duty_unshaded` | 10326 | 7.074299 | 19.635984 | 2.935718 | 187.500098 | 1.23e-12 |
| `always_shade20` | 10305 | 12.699299 | 2.826181 | 2.826181 | 187.500098 | 2.47e-12 |
| `duty_shade20` | 10309 | 7.074299 | 15.330989 | 2.283766 | 187.500098 | 1.64e-12 |
| `always_no_charge` | 9887 | — | 0.298857 | 0.298857 | 155.938870 | 1.56e-12 |
| `energy_only_bound` | 10341 | 0.355556 | 3.712709 | 3.712709 | 187.500098 | 2.58e-12 |
| `conservative_mass` | 10340 | 12.030150 | 3.462180 | 3.462180 | 187.500098 | 2.48e-12 |
| `glider_mass_1p8kg` | 10407 | 12.269231 | 3.372606 | 3.372606 | 187.500098 | 2.56e-12 |
| `capacity60` | 10515 | 13.275688 | 3.499231 | 3.499231 | 187.500098 | 2.77e-12 |
| `capacity80` | 10407 | 11.657632 | 3.575243 | 3.575243 | 187.500098 | 2.55e-12 |
| `low_torque` | 9084 | — | 4.122889 | 4.122889 | 1.500000 | 2.65e-12 |
| `low_traction` | 8921 | — | 4.206041 | 4.206041 | 0.000000 | 2.48e-12 |
| `raw_grade` | 10339 | 12.018182 | 3.492366 | 3.492366 | 187.500098 | 2.55e-12 |
| `active_hold` | 9887 | — | 0.298857 | 0.298857 | 153.938870 | 4.5e-14 |
| `no_brake` | 9887 | — | 0.298857 | 0.298857 | 153.938870 | 3.45e-12 |
| `aged_reserve` | 8640 | — | 0.000000 | 0.000000 | 0.000000 | 1.05e-12 |
| `pi2W` | 10340 | 0.356244 | 6.577140 | 6.577140 | 187.500098 | 2.74e-12 |
| `pi6W` | 10375 | 12.299299 | 2.690646 | 2.690646 | 187.500098 | 2.49e-12 |
| `P105` | 10443 | 10.844870 | 6.421668 | 6.421668 | 187.500098 | 2.31e-12 |
| `always_half_step` | 20303 | 11.945132 | 3.495026 | 3.495026 | 187.500098 | 4.02e-12 |
| `zero_initial` | 10311 | 14.992355 | 2.919208 | 2.919208 | 187.500098 | 2.48e-12 |

## Supported feasibility finding

**Conditional positive traverse; current hardware feasibility remains unresolved.** Fifteen of21 declared model scenarios complete the single187.5001m horizontal-chainage route, gaining33.9290m. That result requires the assumed motor/gearing/traction model, hypothetical enabled pack charging, ideal GNSS/connectivity, and successful ideal mechanical parking. The experiment attempts one route traversal and then parks until72h; it does not show continuous uphill motion for72h or repeated traversals.

Always-unshaded completes at11.949299h after the September 7 local-midnight start (approximately11:56:57CDT). It harvests29.382866Wh at the modeled bus and has only3.498143h awake/Pi-powered across72h, with7shutdowns/6restarts and68.501857h asleep. Thus “always awake” means the Pi remains powered during active mission periods; it must not be described as continuously awake for72h. A4W Pi branch alone would require288Wh at its output over72h, before conversion and all other consumers, far beyond this panel/pack reference.

Duty-unshaded completes at7.074299h (approximately07:04:27CDT), yielding19.635984h awake controller availability but only2.935718h Pi-powered, including2.023990h useful run. Always-unshaded useful run is3.430087h. Duty cycling improves awake controller availability and traversal time under this policy; it does not increase total Pi useful work. Its29.517839Wh served mission load exceeds always-unshaded25.985518Wh because its longer awake availability changes the operating schedule. Compare useful work/availability explicitly rather than interpreting a final SOC or total load as an equal-work efficiency test.

Uniform20% shade delays always-awake completion from11.949299h to12.699299h and reduces awake time to2.826181h. Duty-shaded retains the same first completion time because its initially stored battery and dawn policy suffice for that one traverse; it has only15.330989h awake availability across72h. Neither sensitivity estimates actual forest canopy or establishes an unshaded Afton panel.

The physically unresolved charging control is consequential: charging-inhibited reaches155.938870m, gains27.713655m, does not finish or restart, and retains1.573945Wh unmet background demand despite29.847979Wh available direct solar over the horizon. Zero initial battery charging is independently confirmed. These results do not authorize pack charging.

Parking dominates admissibility: the active2W hold case loses power near2845.886s, rolls back2m and ends153.938870m with116.267039Wh unserved demand; no-brake fails at1070.886s and ends at the same chainage despite ample later energy. That2m displacement is a declared failure surrogate, not a physical rollback trajectory or safe arrest distance. Aged12.6F reserve inhibits admission and makes0m progress. Low torque stops at1.5m; low traction stops at0m. Their continuing solar availability does not force progress.

The energy-only optimistic case completes at0.355556h (~21min20s), while the bounded motor model can fail. Its optimistic result cannot establish real traction, torque, obstacle clearance or hill-climbing capability. Reducing assumed Pi running demand to2W similarly completes before the first night stop (~21min22s), but remains an unmeasured workload hypothesis. Larger P105 improves awake availability to6.421668h but still leaves65.578332h asleep and20.712436Wh spill under the assumed charge cap; increasing panel size alone does not remove storage/charge/parking constraints.

## Priorities and remaining risks

1. Resolve the received pack identity, permitted unattended installed charging profile, usable energy and voltage sag; calibrate thresholds without converting20%/70%energy policy into cell-voltage facts.
2. Demonstrate parking/rollback behavior at the actual loaded mass and route grades. A passive holding solution could remove the modeled continuous2W parking liability, but no such validated mechanism is established here.
3. Measure motor/gearing drawbar force, wheel speed/current, stall and slip on representative terrain. The four effective wheel actuators and motor power relation are assumed, not the actual drivetrain.
4. Measure whole-board compute/controller/camera/radio state profiles and real shutdown hold-up. Duty cycling is useful for ESP availability, while continuous camera/ML navigation requirements would change the workload and energy result.
5. Measure route irradiance/temperature and parked panel attitude. Clear-sky atmosphere, uniform attenuation and replay normals do not measure canopy, terrain horizon or self-shadow.

No additional numerical execution blocker was found in the completed stage038 artifact package. Publication should retain the conditional finding and these failures; include exact raw-step links, the failed037 packaging record, and the prior physical-acceptance boundary. Actual screenshots, page rendering/navigation, graph classification and deployment remain the integration/visual/publication owners’ checks, not results of this numerical audit.

## Checks actually run

`/private/tmp/afton72-venv/bin/python -m unittest tests.test_afton_power_budget tests.test_afton_energy_drive tests.test_afton_solar_mission -q`:31 tests passed. pvlib emits pandas dayofyear deprecation warnings; no test failures. Additional independent Python/csv/gzip/hashlib scripts checked all producing Git input hashes, all 67stage038 output hashes, all exact integration rows, energy/state/time invariants, periodic boundaries and all 035/036 manifest references. No production simulations rerun or shared files edited during this audit.
