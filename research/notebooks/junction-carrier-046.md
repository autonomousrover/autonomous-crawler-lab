# Routed junction carrier and complete alternative comparison

## Question
Can a passive junction carrier preserve the required interfaces, and when does it improve complete one- or five-rover cost and installed mass over a connector harness?

## Hypothesis
The stage was preregistered before routing. A dedicated board could replace selected signal junctions while preserving native camera FPC, GNSS coax and external high-current power assemblies. Acceptance required exact schematic/pad/net reconciliation, no unrouted intended connections, native DRC, reviewed outline/mating geometry and complete accounting. A PCB price or clean DRC alone could not establish a working rover. An unfavorable cost or mass result remained valid.

## Inputs and assumptions
Accepted schematic source is `1bad75fd1d3c325ec945092d500d7b6dd06c1e3c`; accepted fixture/electrical producer is `fac6e8d7125a22ae36805157ea8675569f0d293c`. Final carrier producer is `a019ecfc63d7610c69892f09fd2868c2f7ef4444`, evidence `7b2b2dc330a766b7015ed6d812951b0448888e19`, under `results/junction-carrier/run-05/`. The final population refinements are explicit in these BOMs, rather than overwriting the historical stage 044 inputs.

All 25 required functions and 89 closure IDs remain in both complete alternatives. One installed battery is compared as a replacement, not an additional pack. The common 373.7307 g enclosure CAD basis and assumed donor glider remain separate from manufacturer component masses. Wire, solder, custom-board, fastener and unmeasured assembly mass bases have positive ranges. Prices are dated observations or explicitly named estimates; freight, taxes, tariffs, assembly and labor are unquoted. JP201 remains physically open: the candidate Gens guide excludes unattended charging in the installed model.

## Procedure
Freeze source before each full run; preserve routing, export and review failures. Execute actual KiCad CLI/pcbnew 10.0.8 with Freerouting 2.6.0 and the pinned image/tool hashes. Check all 96 electrical pads against the original accepted XML, junction XML, PCB and both Gerber layers. Reopen the self-contained project and rerun native DRC/parity. Verify fabrication and manufacturing-review archives and exact installed assembly population. Recompute whole-vehicle one/five procurement by MPN, package increment, quantity break, spares and shared tools; cancel shared assumptions before evaluating paired differences.

Run 05 executed 5 December 2026 from 04:25 UTC. Its manifest pins 63 source files and 77 outputs, with Python 3.11.15 and exact native/runtime provenance. The latest covering execution passed 144 tests. Independent review verified hashes, archive closure, native accounting and all four final review corrections. Scientific result figures and actual browser screenshots have distinct provenance. Per-attempt records preserve the original source versions and failures; registration of those detailed historical run nodes was retrospective.

## Observations and raw results
The separate native junction project preserves the original full 20-sheet carrier schematic. It is a 94 × 66 × 1.6 mm, two-layer, 35 µm copper board with 298 segments and 11 vias, 0.35 mm track width and 0.25 mm clearance. Thirteen headers have 44 populated contacts; eight deliberately unused pads and 88 connected endpoints reconcile to 33 nets. The two layers, 107 plated and 17 nonplated drill holes, board outline, assembly drawing, placements and schematic equivalence are exported. Native and portable-package DRC report zero findings/unconnected/parity errors.

The STEP and ray-rendered PNG contain the board only. Thirteen manufacturer connector bodies were unavailable in the pinned official library and remain absent; actual 2D footprints and mating orientation are retained. These are not complete assembled-vehicle 3D models. Manufacturing-review and fabrication ZIPs contain 37 and 10 hashed members respectively plus their manifests. The assembly BOM contains exactly 13 placed headers; the board/integral lands are excluded from component placement.

The corrected candidate mount uses four Würth 970120144 12 mm female/female standoffs and eight Bossard 1422103 M2.5 × 6 screws. With 1.6 mm board and assumed 2 mm tray, engagements are 4.4/4 mm with 3.6 mm between opposing tips. Screw purchase minimum is 200 pieces at $12 even for one or five rovers; 8/40 are installed. Standoff masses are geometry estimates and screw weights are seller gross-weight proxies, not manufacturer installed weighings. Fit, cable sweep, torque and vibration remain unqualified.

| Complete alternative | One-rover materials | Five-rover materials | Nominal installed mass |
| --- | ---: | ---: | ---: |
| Harness | $1,235.12 | $4,539.58 | 1,593.67 g |
| Carrier, OSH Park reference lots | $1,296.40 | $4,597.61 | 1,612.14 g |

A single shared crimper is another $184.72 per fleet. These are purchase outlays including minimum lots and unused spares, not delivered or assembled quotes. The complete BOMs have 520/509 references, of which 20 each are included children and are not double-billed. Installed carrier mass range is 1,129.87–2,117.73 g. After common assumptions cancel, carrier-minus-harness mass is +8.56/+18.47/+30.60 g low/nominal/high. Reference purchase premiums are +$56.78/$61.28/$62.78 for one and +$29.53/$58.03/$78.53 for five.

The area-based OSH Park bare-board lots are $48.08 for three and $96.16 for six. Conditional advertised JLCPCB $2/five pricing changes the nominal full-material difference to +$15.20 for one and −$36.13 for five; PCBWay $5/ten gives +$18.20/−$33.13. Eligibility, assembly and delivered charges can reverse these small differences. AISLER is a source/service comparison without a consistent job quote. No binding production or delivery schedule was obtained.

For five rovers, the harness needs 63.175 m of Alpha 3050 BK005 and buys three 30.48 m spools for $224.55. The carrier needs 58.775 m and buys two for $149.70. The avoided $74.85 spool drives the $36.13 saving under the conditional JLCPCB offer. With enough wire already on hand for either fleet, the carrier costs $38.72 more in additional cash, holding every other purchase fixed.

The 24 AWG wire has a nominal insulation diameter of 0.056 ± 0.002 in. Molex specifies 0.056–0.073 in for the 64016-0201 tool with the selected 43030-0007 and 43031-0007 terminals. The nominal diameter meets the lower limit and the 0.054 in tolerance endpoint falls below it. Verify lot diameter and crimp retention for both designs before assembly. A substitute requires a fresh procurement and mass comparison. [Alpha Wire 3050 construction](https://www.alphawire.com/products/wire/hook-up-wire/premium/3050?popup=pdf) · [Molex tooling specification, page 2](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/applicationtoolingspecificationpdf/640/64016/ATS-640160201-001.pdf#page=2) · [Wire order and fit evidence](../sources/interconnect-2026-12-04/wire-purchase-and-crimp-fit.json)

Replacing the 2200 mAh pack with 750 mAh yields modeled harness/carrier masses 1,546.67/1,565.14 g; one/five materials become $1,212.73/$4,427.63 and $1,274.01/$4,485.66. The replacement is not qualified for this charging interface. Existing mission distance traces were not recalibrated for these detailed masses or added stop overhead.

The large-junction screen allocates 46 populated contacts/35 nets within a 50-position shell, four spare positions, 92 solder cups and two hoods. Its partial hardware cost is $17.04/$78.53 for one/five pairs compared with $28.80/$129.64 modular mating hardware. Fanout, wires, solder, tooling, labor and fit are separately required; this is not a complete third rover quote or validated optimal connector. Camera and RF remain native.

The conservative trace-only common-return tree screen gives a 0.4565 V bound at 1.35166 A using 239.986 mm of series-equivalent trace. Actual parallel current division, contacts, vias and temperature are unqualified. Passing geometry checks does not establish acceptable voltage drop or thermal performance.

## Failures and exclusions
Routing attempts 01–03 and release attempts 01–05 are retained. Early routing/export failures and a missing untracked preferences input prevented releases. Run 04 was rejected because opposing 8 mm screws could not seat in 6 mm standoffs, and its assembly export counted integral lands as a component with obsolete board identity. Run 05 corrects the mechanical stack, exact 13-header population, source attribution and screenshot status. These were desktop corrections, not fabrication evidence.

No hardware order, upload for manufacture, fabrication, assembly or energization occurred. Common custom power boards remain separate physical layout, stability, thermal, fault and qualification work. Stage 045's reserve/supply failures, independent stop qualification and incompatible unattended pack use remain open. No motor payload, contact interruption, converter stability, installed weight or autonomous acceptance follows from these exports.

## Interpretation
For the reference small-volume material objective, the harness is less expensive and lighter. A carrier remains a conditional serviceability/assembly alternative, especially where qualifying promotional PCB pricing and repeated assembly justify it. Neither is an unconditional optimized or qualified vehicle. The useful next decision is a bounded bench alternative with explicit physical qualification gates, rather than a claim that a cheap bare PCB completes the solar rover.

## Limitations
Broad shared mass estimates dominate absolute weight uncertainty. The board-only 3D model lacks connector bodies. Actual fit, manufacturing yield, rework, labor, environmental retention, aggregate current, temperature and delivered procurement remain unknown. Current complete BOMs supersede provisional comparison figures for this candidate, while old mission assumptions and original evidence remain unchanged.

## Next steps
Publish the full schematics, editable fixture, electrical traces, carrier manufacturing files and per-reference procurement/mass records under the power/interface system pages and MCP. Resolve supported pack/charging use, measured whole-board power and shutdown energy, reserve, motor/stop capability and physical fit before an autonomous field claim. A changed layout, reserve, pack or mission budget requires a new experiment node.
