# Afton 72-hour input audit and state budget

Audit date: 2026-12-03. This is a source review and explicitly assumed allocation
model, not a hardware measurement. It covers the provisional electrical stack,
its storage/conversion paths, all modeled consumers, inherited evidence and
important unknowns. Original trail photographs are not inputs to this budget.

## Evidence identity and classification

- **Measured:** none of the vehicle current, usable battery energy, panel yield,
  motor torque, parking current or computer state powers has been measured.
- **Manufacturer-specified:** properties of the exact candidate parts below,
  subject to received-revision confirmation. Typical values are not guaranteed
  operating maxima and bare-module data are not complete-board consumption.
- **Calculated:** nominal pack Wh, capacitor bank values, nominal resistor
  dissipation, source-derived antenna delta and bus conversion arithmetic.
- **Assumed:** all state allocations and efficiency/range choices in
  [power-budget.json](../../../configs/afton72/power-budget.json). Exploratory
  ranges are not tolerances, confidence intervals, calibrated distributions or
  validated hardware limits. Unknowns stay unknown even when a scenario requires
  a numeric hypothesis.

The producing source for `solar-powerpath-015` is lab commit
`bbc7f38ed87efbac24161d242e981e6883331ee4`; its retained
[manifest](../../../results/solar-power/run-manifest.json) reports Python 3.11.15,
Matplotlib 3.11.2. The producing source for `solar-revised-energy-026` is
`0968301dc845d7f25a7bc9d1ba5c6fefe4f0826c`; its
[manifest](../../../results/solar-revised-energy/manifest.json) reports
Python 3.11.15, NumPy 2.4.6 and Matplotlib 3.11.2. Later captures have separate
provenance. These historical versions are not inferred from today's environment.

Read-only checks in the original checkout matched all four stage015 input hashes
and all 33 stage026 input/source hashes. Recomputing stage026 in the current Python
returned139 cases, 25 complete, maximum ledger residual8.633094239485217e-13 Wh.
Recomputing the reserve model returned4.325 s / 25.95 J delivered for12.6 F / 6 W and
5 s / 30 J for20 F / 6 W. These are numerical consistency checks, not recreated hardware
measurements or a full Git-object artifact audit. The new stage's producing
manifest must separately record its actual Python version and frozen input hashes.

## Recovered candidate stack and source-linked inputs

| Element | Evidence and recovered value | Uncertainty / use in new model |
| --- | --- | --- |
| Rover/base actuation | Redcat Ascent 18 HS brushed candidate, RC180 motor, HX-M4K servo, INJORA MB100-G2 ESC in [inventory](../../../configs/solar/revision-inventory.json) and [BOM](../../../configs/integrated-electronics/bom.csv) | Actual delivered revisions, gearing, torque constants, stall current, ESC/BEC efficiency and braking unmeasured. Motor electrical power comes from separate route model; this budget never adds a6/12/20W legacy motion allocation. |
| Battery | [Redcat RER31100](https://www.redcatracing.com/products/rer31100): manufacturer describes2S7.4V750mAhLiPo/JST. Calculated7.4V×.75Ah=5.55Wh **nominal** | No measured usable-energy range, internal resistance, sag, discharge curve or qualified protection. Mission may use declared .6/.8/1.0×nominal capacity sensitivities as assumptions; none is a battery specification. Mass60g with35–80g inherited allocation is not weighed. |
| Battery energy bookkeeping | [stage026 protocol](../../../configs/solar/revision-energy-protocol.json): assumed80%initial,20%stop reserve,.90charge/.92discharge efficiency | Scheduling reserve is not a cell cutoff voltage. Mission engine applies storage efficiencies; load_budget does not. No justified voltage-vs-SOC curve exists. |
| Solar P126 | [August2026R3C PDF](https://voltaicsystems.com/content/P126_ds.pdf): manufacturer expected STC2.21W,79g | Expected STC already includes cell-cutting/lamination effects; do not deduct them twice. Irradiance, temperature, orientation and shade remain separate modeled inputs. No measured installed-yield range. |
| Solar P105 alternative | [August2026R9C PDF](https://voltaicsystems.com/content/P105_ds.pdf): expected STC4.98W,188g | Larger/heavier alternative; retain its mass change in route coupling. Not an extra second panel in the baseline. |
| Solar charger | [BQ25798 SLUSDV2C](https://www.ti.com/lit/ds/symlink/bq25798.pdf):1–4S,buck-boost,3.6–24Vinput,sampled-VocMPPT;17µAtypbattery-only/500nAshutdown | Whole-board operating losses are not calibrated. Mission owns PV→bus conversion; load_budget does not add solar losses. Quiescent allowance is included in carrier overhead. |
| Charging gate | Manufacturer battery page requires LiPo charger but supplies no pack-specific permitted charge current/voltage/temperature profile | OEM-unknown baseline inhibits charging. Legacy .15/.375A×8.4V limits are optimistic hypothetical energy caps, with no CC/CV taper or cell-voltage model. Enabled-charging missions must disclose the entire assumed profile. BQ25798 reset/watchdog can restore1A/8.4V/7VSYS for2S; functional guards are not built interlocks. |
| Pack protector/gauge | [BQ28Z610-R1 SLUSE07B](https://www.ti.com/lit/ds/symlink/bq28z610-r1.pdf):1–2S monitoring/protection and balancing using external FET/shunt circuitry | FETs,shunt,settings,cell taps,NTCs,balance current and thresholds unselected. IC/pack balancing/bias consumption covered by new inclusive carrier allocation, not individually calibrated. |
| AON source | [Pololu 2850 D24V25F5](https://www.pololu.com/product/2850), then ESPDevKit onboard3.3VLDO | Manufacturer typical buck efficiency85–95%, no-load<1mA, disabled10–20µA/Vinput; voltage accuracy±4%, dropout load dependent. Budget assumes combined .85rail efficiency with .75–.95sensitivity. No thermal/current margin demonstrated at low pack voltage. |
| Controller/ESP radio | ESP32-S3-DEVKITC-1-N8R8; ESP Wi-Fi,GNSS and antenna inclusive aggregate | Inherited .916Wawake=.85Woldaggregate+.066Wantenna delta; sensitivity .5–1.5 W. Coordinated .316Wday/.03Wnight with assumed .158–.632/.015–.06W ranges. These are complete group allocations, not sourced individual chip powers. DevKit LDO/LEDs/GNSS backup included. |
| GNSS receiver | SparkFunGPS-18037/MAX-M10S. [u-blox UBX-20035208R08](https://content.u-blox.com/sites/default/files/MAX-M10S_DataSheet_UBX-20035208.pdf): default3Vcontinuous tracking examples9.5mAVCC+2.3mAV_IO(~35.4mW), acquisition11.5+2.3mA; startup supply can reach100mA | Bare receiver examples exclude breakout LEDs and antenna. Included in controller aggregate; never add this35.4mW again. Ideal availability is a mission assumption, not receiver validation. |
| GNSS antenna | [Maxtena M1575HCT-15A-SMA,100-00028-07](https://maxtena.com/Products/Antenna-Solutions/GNSS-antennas/Helical-GNSS-Antennas/Single-Band-GNSS-Antennas/M1575HCT-15A-SMA), [drawing0 PDF](https://maxtenawwwstorage.blob.core.windows.net/products/5%2Fdoc%2F100-00028-07.pdf):30mAtyp at3.3V,1.5–3.7Vsupply,10.6gtyp | Legacy delta.066W comes from3.3V×(30−10)mA; .033/.066/.100Wdelta sensitivities are assumptions. SparkFun33Ωfeed drops.99V at30mA, implying~2.21Vantenna; published3.3Vcurrent/gain are not verified installed. Receiver50mARF-output limit is operating limit,250mAabsolute max is not headroom. GNSS VCC must switch off for antenna-night savings. |
| Pi/camera/storage/radio | RaspberryPiZero2W+CameraModule3Standard+officialStandard–Mini500mmCSI+unselectedmicroSD32GB+Pi Wi-Fi | Inclusive run4Wwith2–6Wassumed range. Boot6W30s(4–8W),shutdown3W10s(2–6W),externallyoff.005W(.001–.02W). Camera acquisition, image processing and Wi-Fi transfer share the inclusive compute allocation; no additional inference/camera/radio watts are silently added. No measured state profiles or timings. |
| Compute conversion | Solar inventory excludes old REG2Pololu 2851. Replaced by [TPS2121](https://www.ti.com/lit/ds/symlink/tps2121.pdf)+[TPS63070](https://www.ti.com/lit/ds/symlink/tps63070.pdf) reserve mux/buck-boost candidate | Assume .85efficiency(.75–.95) including branch conduction. TPS63070Rev B50µAtypIQ/2Aat4→5V;3.6Ais switch current. Do not also add old REG2conversion or no-load loss. |
| Shutdown storage |8[Eaton HV1030-2R7106-R](https://www.eaton.com/us/en-us/skuPage.HV1030-2R7106-R.html)10F2.7Vcells,2S4P=20Fnominal. Calculated conservative12.6F=20×.9×.7 | At5V total stored energy.04375Wh;5→4Vuseful capacitor difference.01575Wh before losses. Nominal17mΩbankESR,aged.034Ω and path.15Ωassumptions. Stage01512.6F6W5s fails at4.325s. Do not infer shutdown guarantee from stored joules alone. |
| Reserve management | [BQ24640Rev A](https://www.ti.com/lit/ds/symlink/bq24640.pdf), [BQ33100Rev C](https://www.ti.com/lit/ds/symlink/bq33100.pdf) | BQ33100normal<660µA/shutdown<1µA; startup5.2–5.5Vrequires externalqualifiedbias, not5Vbankalone. Legacy recharge1.25Wlimit/.85efficiency/30%packgate are assumptions. Manager IC quiescent included carrier; .004Wcap leakage/balance allowance(.002–.02W) separate. |
| Pi bleed | [BOM](../../../configs/integrated-electronics/bom.csv) nominal1kΩon5V_PI | Calculated25mWat5V. Apply only boot/run/shutdown, divide compute efficiency once. Off state has no energized5Vbleed. Fixed nominal resistor calculation, no real tolerance/rail distribution modeled. |
| Carrier background | AHCT125,HC74,HC08×2,HC14,TPS3431,TPS3808×2,TPS259470A,INA226,LVC2G125×3,2N3904×5,pullups,dividers,status indicators,pack NTC/bias and power-management IC quiescent | **New inclusive assumption:**.05Wactive(.02–.2),.01Wsleep(.003–.05). Explicitly excludes Pi bleed/cap leakage/controller/compute groups. Includes pack-balancing/bias uncertainty. Replaces legacy .005Wsolar-supervisor allocation rather than adding to it. Not a calculated sum of datasheet maxima. |
| ESC/BEC and steering | CandidateESC+BEC and steering servo | **New/inherited assumed electrical allocations:**.03WawakeESC/BEC idle(.01–.2),0sleep only if switched branch isolated. Incremental steering.15Wdriving(.03–.5); holding2W(.5–6)incremental active braking. All already bus-side; no extra conversion division. Physical hold and branch switching remain unverified. |
| Passive inventory | CSI/coax,PCB,cables,connectors,fuses,mounts,insulation,panelsupport,seals,fasteners and empty rear camera provision | No standalone electrical load. Cable/FET/shunt conduction included aggregate efficiency; mass/geometry affect route model. INA22610mΩcompute shunt hasI²Rloss, but adding it independently requires replacing corresponding aggregate-loss assumption. No second camera installed or powered. |

The exact provisional inventory remains a candidate list. No completed fit or
simulation establishes electrical current ratings, actual installed hardware,
charging permission, weather sealing, motor torque or physical climbing.

## State model and electrical boundaries

`load_budget(state, compute_phase='run', compute_mode='always', params=None)`
returns a `components` dictionary of disjoint **DC bus-side W**, `total_w`, the
resolved compute phase and the motor exclusion boundary. Flat `params` overrides
replace JSON parameter values. No energy integration or production experiment
runs on import.

- `driving`: awake/coordinated-day controller, inclusive compute, active carrier,
  ESC/BEC idle, incremental steering and cap leakage. Route motor electrical W
  is explicitly0 in this function and added once by the route/mission engine.
- `parked_awake`, `sensing`, `image_processing`, `wifi_transfer`: same inclusive
  compute baseline; no additive workload increment inferred without measurement.
- `boot` / `shutdown`: force the relevant compute state and powered-rail bleed.
- `holding`: parked-awake plus assumed2Wactive brake. This energy provision does
  not prove that the brake can resist slope torque or that a deenergized rover
  will remain stationary. Mission must retain hold-failure/rollback cases.
- `sleep`: .03Wcontroller,.01Wcarrier,external-offcompute,.004Wreserve overhead;
  no Pi bleed,steering or ESC/BEC idle, conditional on physically isolated actuation.

Always-awake Pi is the baseline with initial boot then continuous run while the
mission is awake. Periodic comparison:900 s cycle=30 s boot+90 s run+10 s shutdown+
770 s off. The caller computes phases and commands sleep/stopping. `compute_mode`
`always` and `periodic` honor an explicit supplied phase to permit graceful
transitions; `off` forces external off. Sleep forces external off in every mode.
Successful mission work after cold boot must wait for modeled boot completion.

Rail allocations divide by their respective efficiency once. ESC/BEC,steering,
holding and reserve leakage allocations are already expressed at the bus boundary.
Battery charge/discharge losses and PVconversion belong to the mission ledger.
Carrier .05/.01W includes power IC quiescent and pack management uncertainty;
controller group includes its radio/GNSS/antenna; compute includes camera/SD/PiWiFi.
Do not add separate manufacturer typical currents to these inclusive terms.

The constant .004 W reserve overhead is a conservative equivalent bus load, even
when the physical reserve is empty; this simplified budget does not track its
voltage-dependent leakage. A mission that instead subtracts cap leakage from
stored cap energy must remove the equivalent bus term to avoid double counting.
Reserve charging and shutdown discharging require a separate capledger; the
reserve never supplies ordinary drive energy. The model does not hide a
second legacy REG2,solar-supervisor or motion load allocation.

## Reuse and new-model requirements

The old energy ledger and periodic-overlap functions can be reused after their
conservation tests. The151-row inventory,retained primary sources,geometry/mass,
shutdown transient failures and fixed-version manifests remain evidence inputs.

Stage026 uses a synthetic06–18sineprofile and assumed6/12/20Wmotion; its schedule
continues after energy depletion and records unservedenergy. It has no Pi-always-
awake option, actual stop/restart or route-progress coupling. Its successful
schedule counts cannot establish72-hour feasibility. New stages need pvlib date/location
solar,explicit panel attitude/shade assumptions,force/motor/traction/parking checks,
persistent position/storage state,hysteresis and an energy ledger across nights.

Prioritize measurements of received pack usable Wh / sag / charging permission; weighted
rover drawbar force, wheel speed, motor current / stall and slope hold; whole-board
awake / sleep / boot / shutdown / camera / Wi-Fi profiles; and route panel irradiance / temperature.
Duty cycling and a larger panel are candidates for simulation comparison, not
accepted design changes. Actual hardware acceptance remains a separate milestone.

## Reproduction and acceptance checks

Unit checks: `python3 -m unittest tests.test_afton_power_budget -v`.
Before implementation all 7 tests failed for missing budget implementation;
after implementation all 7 passed. They check independent arithmetic,one bleed term,
no route motor double count,sleep reduction,inclusive workload labels,hold increment,
phase/parameterboundaries and invalid-input rejection. No production budget
experiment was executed during this recorder task.

After integrationowner preregistration / source freeze only:
`python3 -m experiments.afton_power_budget --output results/afton-power-budget`.
The runner refuses nonempty outputs and writes budget JSON,an SVG figure and an
execution manifest with actual runtime, source commit and input/output hashes. Root owns
notebook/registry/graph integration and routes figure / actual browser capture to the
visual recorder. The SVG is a result figure, not a browser screenshot.
