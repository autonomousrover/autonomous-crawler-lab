# Pi wake and shared-battery source discovery

Reviewed 2026-12-03. This is manufacturer-source discovery and input auditing,
not a purchasing selection, battery qualification or hardware charging approval.
No repository files or registries were edited. Structured records are in
[piwake-batteries.json](../../../configs/pi-wake-battery/packs.json); original downloaded
bytes, separately labeled web extractions and their SHA-256 values are in
[the source manifest](sources.json).

## What the evidence supports

Six real complete-product packs provide a useful **numerical** capacity/mass
screen. Five have manufacturer mass and discharge-rating evidence; the existing
Redcat baseline retains explicit missing mass/current data. None has enough
retrieved documentation to qualify the complete crawler charging/protection
installation. Gens ace's charging guide calls for supervised charging outside the
model and disconnection when full, so these products cannot be labeled supported
for unattended installed solar charging. All enabled charging cases remain
hypothetical architecture comparisons.

The tempting 3000 mAh transmitter pack is separately recorded and excluded from
the shared-propulsion shortlist because its manufacturer supplies no discharge
current limit. Use the documented 3300 mAh propulsion product near that size;
do not assign the transmitter pack an invented C rating to achieve a lighter
mass point. These are a bounded candidate set, not a global optimum search.

## Primary-source candidate screen

Nominal energy below is calculated as manufacturer nominal 7.4 V multiplied by
capacity. **Usable energy is unknown for every candidate**; 0.6/0.8/1.0 usable
fractions are proposed sensitivities, not delivered-energy specifications. C-rated
current is calculated from advertised discharge C and capacity using the
manufacturer's guide; it is not verified connector, BMS, wiring or installed
capability. Peak current/time, DC impedance and voltage-sag curves are null unless
separately documented. No such peak/sag evidence was found for these six packs.

| Complete product / primary source | Nominal capacity / energy | Manufacturer pack mass and dimensions L×W×H | Advertised discharge / calculated continuous current | Main / balance interface | Status |
| --- | --- | --- | --- | --- | --- |
| [Redcat RER31100](https://www.redcatracing.com/products/rer31100) | 750 mAh / 5.55 Wh | **Unknown**; inherited model allocates 60 g, range 35–80 g. Manufacturer dimensions unknown. | Unknown / null | JST, exact family/polarity unspecified / unknown | Existing reference only; missing mass, current and pack charging limits |
| [Gens ace GEA8502S60E2](https://gensace.de/products/gens-ace-850mah-7-4v-2s1p-60c-lipo-battery-pack-with-ec2-plug) | 850 mAh / 6.29 Wh | Approx. 55 g; 58×32×20 mm | 60 C / 51 A | EC2 / JST-XHR-3P | Credible small-pack numerical point; no whole-system qualification |
| [Gens ace GEA15002S40D](https://gensace.de/products/gens-ace-1500mah-2s1p-150c-lipo-battery-pack) | 1500 mAh / 11.10 Wh | Product says approx. 70 g; collection says 71 g. 70×35×15 mm. | 40 C / 60 A | T/Deans / unknown in retrieved product text | Credible compact numerical point; balance interface unresolved |
| [Gens ace GEA222S60X76GT](https://www.genstattu.com/gens-ace-2200mah-2s-60c-7-4v-hardcase-g-tech-lipo-battery-pack-with-xt60-plug/), long PN GA-B-60C-2200-2S1P-HardCase-76-GT | 2200 mAh / 16.28 Wh | 107 g ±20 g; 92.8×31.8×17.6 mm. Listed dimension tolerances ±5/±2/±2 mm. | 60 C / 132 A | XT60 / G-Tech-3P; 12 AWG main lead 80 mm, balance lead 65 mm | Stronger complete-product documentation; stale application prose says Deans, conflicting with exact SKU/spec XT60 |
| [Gens ace GEA332S30X6GT](https://gensace.de/products/gea332s30x6gt) | 3300 mAh / 24.42 Wh | Product approx. 172 g; collection 173 g. 134×43×13 mm. | 30 C / 99 A | XT60 / unknown in retrieved product text | Credible near-3000 propulsion point; larger envelope requires fit/CG study |
| [Gens ace GEA50002S14NV](https://www.genstattu.com/gens-ace-5000mah-2s-140c-7-4v-hardcase-63-shorty-redline-2-0-series-lipo-battery-with-5-0mm-bullet/), long PN GA-B-RL-140C-5000-2S1P-HC63 | 5000 mAh / 37.00 Wh | 213.66 g ±20 g; 96.2×46.18×24.66 mm. Listed dimension tolerances ±5/±2/±2 mm. | 140 C / 700 A advertised arithmetic, **not** a usable whole-system rating | 5.0 mm bullets / balance interface not listed | High-capacity endpoint; new lead/adapter mass and balance access unresolved |

The 5000 mAh URL contains “HV” while the actual product title, exact PN and
specification table give 7.4 V. The separate 7.6 V variant must not be substituted
or charged using a higher target. Verify the delivered label before hardware
selection. High C ratings are not necessary evidence of better rover efficiency.

For approximate masses without formal tolerance, the JSON declares an **assumed**
±10% screening band around the product/collection extrema. The 2200/5000 ranges
use the publisher's explicit ±20 g. Product/collection differences are recorded,
not averaged into unsupported precision. Shopify pages simultaneously display
“Unavailable” and positive stock counts; current regional availability is
unverified. US product stock statements are dated observations, not assurances.

### Why the 3000 mAh transmitter pack is not selected

[GEA30002STXJ / GA-B-TX-3000-2S1P-JST](https://www.genstattu.com/GA-B-TX-3000-2S1P-JST)
is a real 2S 7.4 V, 3000 mAh / 22.2 Wh complete transmitter pack. Its US page gives
104 g, approximately 98×28×18 mm in the specification table, JST main connector,
22 AWG main wire and JST-XHR-3P balance connector. The page supplies “TX” rather
than a numerical discharge C rating, and no burst guarantee. Narrative length
97 mm vs table 98 mm, ±10 g vs ±20 g and differing EU 105 g / 98×29×17 mm are
retained conflicts. A smaller case or lower mass cannot establish suitability
for shared motor, servo and boot bursts. Do not infer a current limit from the
22 AWG label or a generic connector family.

## Charging and protection evidence

The [current manufacturer LiPo guide](https://gensace.de/pages/lipo-battery-guide)
and [US copy](https://www.genstattu.com/bw/) set a general 1 C ceiling unless a
product-specific rate or approved charger combination differs; standard LiPo
cells must not exceed 4.2 V. They prohibit charging below freezing or while hot
above 100 °F and set a 140 °F discharge-temperature guard. They require supervision,
charging outside the model and disconnection after full charge. These handling
rules are not an installed solar CC/CV qualification.

The 3300 product specifically recommends 1–3 C, calculated as 3.3–9.9 A. Other
candidates lack a retrieved pack-specific charging-current statement, so those
fields remain null. Generic 1 C guidance is separately recorded and cannot
supply a complete profile, taper/termination, label settings, balance algorithm
or pack-specific thermal limits. Redcat specifies only use of a LiPo charger.
Protection presence, thresholds and internal balancing are unknown for all six;
a hard case or a G-Tech identification chip is not proof of a BMS.

Keep the existing shared BQ28Z610-R1 protection/balancing board in the CAD mass
once. Its actual FET/shunt ratings, programmed thresholds, balance current,
cell-tap access, temperature sensors and current paths remain unresolved. Exposed
balance connectors may provide cell taps, but exact pinout/connector compatibility
must be checked; candidates with unlisted interfaces are conditional. If a revised
board is needed, add only its incremental mass and consumption.

Keep P126 and the same charger cap for the primary comparison: an assumed
0.15 A × 8.4 V = 1.26 W cap with the previously declared efficiency/taper, while
retaining the charging-inhibited control. A larger pack does not justify a
proportionally larger current. Actual charging is limited by the smallest of
contemporaneous panel surplus, charger capability, battery-qualified current,
and temperature/protection permission. Panel output and shared loads may dominate
well below a pack's advertised C ceiling. No supported pack-specific sag model
was recovered; converter UVLO/current/thermal behavior must remain a separate gap.

## Mass accounting for one shared pack

Nominal loaded mass is 1.396260689 kg, including an unmeasured 60 g battery
allocation and the already included shared BMS. Use

`new mass = 1.396260689 − 0.060 + complete new pack + incremental adapter/mount`.

Do not add a second battery, a second BMS or all original wiring again. Publisher
net mass describes the complete product, but exact lead inclusion is not separately
certified; weigh the delivered assembly. New adapter/mount allocations below are
explicit model choices. They include only new mating connectors, adapter leads
and mounting changes; the 5000 bullet pack especially needs a real harness design.

| Candidate | New adapter/mount allocation, assumed g (range) | Nominal new vehicle mass, kg | Increment vs current model, g |
| --- | ---: | ---: | ---: |
| Redcat reference | 0 (0–0) | 1.396260689 | 0 |
| Gens 850 | 5 (2–10) | 1.396260689 | 0 |
| Gens 1500 | 5 (2–10) | 1.411260689 | 15 |
| Gens 2200 | 8 (3–15) | 1.451260689 | 55 |
| Gens 3300 | 8 (3–15) | 1.516260689 | 120 |
| Gens 5000 | 12 (5–25) | 1.561920689 | 165.66 |

Propagate the old 35–80 g allocation, new pack/adapter ranges and actual glider/dry
platform uncertainty. The 600 g glider is also an assumption. Preserve covariance:
if a baseline-total uncertainty already includes old-pack variation, subtracting
that pack must not independently add the same uncertainty again. The equation
is a mass screen, not a payload rating, validated enclosure fit or center-of-gravity
acceptance. Larger packs need subsequent geometry, retention and contact checks.

## Wake and standby power re-audit

Current relevant records are `solar-powerpath-015`, `afton-power-budget-035`,
`afton-route-energy-036`, failed-package037/audited038, and the planned protocols
`pi-lifecycle-002`, `edge-cloud-hybrid-005`, `fresh-observation-fusion-006` and
`controller-power-layout-007`. Those protocols already require separate ready,
heartbeat and shutdown-complete signals, bounded retries, off-domain tests,
freshness rejection, reconnection and timeout cases. Reuse the questions and
failure coverage; do not relabel their planned records as executed.

The published 038 always-requested reference indeed completes one 187.5 m uphill
route conditionally, but powers Pi for only 3.498143 of 72 h. The initial awake
window is 17.8481 min; six restart-to-stop windows are 30.0408–33.3443 min. No
continuous operation, physical climb, autonomous charge or physical reserve
startup is demonstrated.

### Controller wake path and radio budget

The [ESP-IDF 6.1.1 ESP32-S3 sleep documentation](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/sleep_modes.html)
says ordinary deep/light sleep powers down wireless and loses the connection;
timer wake can resume the application to poll. Maintaining association instead
uses modem sleep plus automatic light sleep. Thus an unpowered radio cannot
receive an instantaneous cloud request. Queue requests server-side for the next
bounded poll, or retain an explicitly powered connection. Local safety and
energy admission remain authoritative during outages.

The [ESP32-S3 datasheet v2.2](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf)
quotes chip-only typical 7 µA deep sleep and 240 µA light sleep, with configuration
and PSRAM caveats. Its active Wi-Fi examples give 340 mA TX peak at 3.3 V/21 dBm
and 88 mA RX under the stated idle/peripheral conditions. These are not whole
DevKit, regulator, LED, GNSS or antenna currents. They do not validate replacing
the inherited board sleep allowance with 7 µA.

Retain these classifications and boundaries:

| Budget item | Existing allocation / evidence | New-study requirement |
| --- | --- | --- |
| ESP32 DevKit + ESP Wi-Fi + GNSS breakout + active antenna | Assumed inclusive 0.916 W awake, 0.316 W coordinated day, 0.030 W sleep at rail; awake sensitivity 0.5–1.5 W | Keep inclusive accounting. Replace sleep with charged active intervals for wake/reconnect/poll; do not add a second ESP/Wi-Fi group. GNSS reacquisition/bias must be covered or switched off explicitly. |
| Carrier/supervisors/protection | Assumed 0.050 W active / 0.010 W sleep, including logic, watchdog, monitors, power-IC quiescent and pack-balance/bias | Survives waits. Retain separate off-domain/backfeed and stuck-switch faults; a GPIO command does not establish isolation. |
| Pi off | Assumed 0.005 W rail; does not mean powered Linux halt has this draw | External switch plus isolated interfaces is required; failed-on switch must retain real compute demand. |
| Pi session | Assumed 6 W ×30 s boot, inclusive 4 W useful work, 3 W ×10 s clean shutdown; compute/rail conversion 0.85 | Camera/processing/upload share inclusive work load unless explicitly replaced by task-specific measured profiles. Admission includes every phase, timeout allowance and control reserve. |
| Pi bleed | Calculated 25 mW at nominal 5 V across 1 kΩ | Charge only while rail energized. Avoid duplicate cap/output conversion losses. |
| Shutdown cap | Separate 20 F nominal /12.6 F aged transient model; 0.004 W leakage/balance assumption | Useful 5→4 V energy is not full capacitor stored energy. Preserve voltage/ESR/current qualification and unresolved manager cold start; cap does not create an independent mission battery. |
| AON regulator | [Pololu D24V25F5](https://www.pololu.com/product/2850): typical efficiency 85–95%, no-load <1 mA, disabled current10–20 µA per input volt | Whole-board rail/current/headroom unqualified near low 2S voltage. Existing 0.85 rail conversion and inclusive overhead must not double count IQ/conduction. |
| Motion and parked holding | Effective motor model uncalibrated; assumed 2 W hold can fail when unpowered | Wake is not a remedy for measured/known insufficient torque or traction. Keep intentional waiting, stale position, rollback and stalled propulsion distinct. |

The old sleep-equivalent floor is approximately
`(.030+.010+.005)/.85 + .004 = .05694 W`, about 1.3666 Wh/day before wake/poll
increments or slope holding. At that floor, a 72 h wait costs about 4.10 Wh.
This is an assumed circuit-wide budget, not a measured device state. A continuous
2 W holding liability alone costs 48 Wh/day, so it cannot be hidden in a “sleep”
case while comparing recharge waits under the current panel.

Illustrative polling sensitivity: replace 5 s of controller sleep with 0.916 W
awake every 300 s. Incremental bus energy is
`(.916−.030)/.85 ×5/3600 = .001448 Wh/poll`, or approximately 0.417 Wh/day.
It is **not** a measured reconnect/poll transaction or a guaranteed network
latency. Reconnection, authentication/DHCP/TLS, retry/backoff and GNSS reacquisition
may cost more. Sweep transaction duration/poll interval and report unavailable or
late cloud requests. No alternative controller is recommended without whole-board
power/interface/wake evidence.

## Remaining measurements and qualification gates

1. Weigh the actual old assembly and complete candidate packs with connectors,
   adapters and retention; measure envelope/CG and actual glider mass.
2. Obtain exact pack label/manual data for charge current, CC/CV termination,
   temperature and allowed installed use; verify cell taps, protection and polarity.
3. Measure shared-pack current and sag under simultaneous boot, radio, motor,
   steering, stall and hold loads. Advertised pack C is not the system peak rating.
4. Measure controller wake/reconnect/poll and Pi ready/work/shutdown distributions;
   test stuck switches, off-domain paths and reset/fault behavior.
5. Model common useful-task service requirements with charged waiting and bounded
   retries. Separate extra initial energy from later harvested-energy cycles.

The six-pack JSON keeps missing specifications null and separates screening
admissibility from hardware/charging admissibility. A minimum model-selected pack
may be a useful next measurement candidate; it is not a qualified hardware choice.


## Complete consumer accounting

Every retained consumer and conversion stage is enumerated by the inherited [035 allocation audit](../afton72/input-audit.md) and [power-budget configuration](../../../configs/afton72/power-budget.json). This study replaces always-awake scheduling only: controller sleep, active GNSS/antenna and timer radio reconnect phases use mutually exclusive inclusive groups; carrier sleep/active includes protection and monitoring quiescent draw. Pi camera, SD and upload radio are inclusive in4W useful work, not additive loads. ESC idle/steering/motor are separate while driving. Reserve leakage is charged from actual reserve storage, its refill has conversion loss; normal main-bus shutdown is budgeted and the bank is qualified as a backup. Aggregate efficiencies include switching conduction; an extra .002Wh per admitted session is a separately declared inrush/switch-event allowance, not measured. No new controller silicon is selected using chip-only current. All added numerical values are preregistered assumptions in protocol.json, not manufacturer measurements.
