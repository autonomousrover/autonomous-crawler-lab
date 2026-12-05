# Complete rover alternatives

The comparison retains the 25 required assemblies and 89 interfaces in both variants. Each rover carries one Gens 2200 mAh pack in the main table. The reference purchases bare junction boards at the published OSH Park two-layer rate. All figures are research estimates in USD or grams.

| Rover | Fleet | Material purchase, low / nominal / high USD | Used materials USD | Installed mass per rover, low / nominal / high g |
|---|---:|---:|---:|---:|
| Harness | 1 | 1,000.20 / 1,235.12 / 1,935.74 | 888.54 | 1,113.87 / 1,593.67 / 2,094.56 |
| Harness | 5 | 3,883.12 / 4,539.58 / 6,504.82 | 4,418.56 | 1,113.87 / 1,593.67 / 2,094.56 |
| Carrier | 1 | 1,062.98 / 1,296.40 / 1,992.52 | 905.23 | 1,129.87 / 1,612.14 / 2,117.73 |
| Carrier | 5 | 3,942.65 / 4,597.61 / 6,553.35 | 4,508.77 | 1,129.87 / 1,612.14 / 2,117.73 |

Both fleets require one $184.72 Micro-Fit crimper under the purchase scenario. Actual shipping, tariffs, taxes, tooling already on hand, third-party assembly and lead time remain unquoted. The complete per-reference BOMs include bought-module contents and identify the parent that pays for them. The separate order files show actual lots and spares. Wire quantities count scheduled millimetres, while orders buy 30,480 mm spools.

## Paired differences

| Fleet | Shared matched purchase USD | Carrier minus harness purchase, low / nominal / high USD | Used-material delta USD | Installed mass delta, low / nominal / high g |
|---:|---:|---:|---:|---:|
| 1 | 1,215.71 | 56.78 / 61.28 / 62.78 | 11.61 / 16.69 / 19.44 | 8.56 / 18.47 / 30.60 |
| 5 | 4,375.90 | 29.53 / 58.03 / 78.53 | 64.83 / 90.21 / 103.95 | 8.56 / 18.47 / 30.60 |

Shared chassis, enclosure, electronics, installed raw-pack connector and identical unit assumptions cancel before propagating the differential ranges. The board adds laminate, copper, mask, solder and four standoffs with eight screws. It saves 880 mm of AWG24 wire. The wire-to-wire harness has lower installed mass throughout the paired interval.

The mounting stack uses one 6 mm M2.5 screw through the 1.6 mm board and another through the 2.0 mm tray, seating into a 12 mm female/female brass standoff tapped 6 mm at each end. Nominal engagements are 4.4 mm and 4.0 mm, end-depth margins 1.6 mm and 2.0 mm, and the opposing tips clear by 3.6 mm. Four mounting points use eight screws and four standoffs. The selected screw listing sells in multiples of 200; that purchase quantity is separate from installed mass. Confirm tray holes, vertical fit and retention in hardware.

## Bare-board vendor sensitivity

| Vendor | Fleet | Boards purchased | Board outlay USD | Whole carrier material USD | Carrier minus harness USD |
|---|---:|---:|---:|---:|---:|
| JLCPCB | 1 | 5 | 2.00 | 1,250.32 | 15.20 |
| PCBWay | 1 | 10 | 5.00 | 1,253.32 | 18.20 |
| OSH Park | 1 | 3 | 48.08 | 1,296.40 | 61.28 |
| AISLER | 1 | Unquoted | Unquoted | Unquoted | Unquoted |
| JLCPCB | 5 | 5 | 2.00 | 4,503.45 | -36.13 |
| PCBWay | 5 | 10 | 5.00 | 4,506.45 | -33.13 |
| OSH Park | 5 | 6 | 96.16 | 4,597.61 | 58.03 |
| AISLER | 5 | Unquoted | Unquoted | Unquoted | Unquoted |

The 94 × 66 mm outline fits the advertised 100 × 100 mm size ceiling. Promotions depend on the final finish, stackup, minimums, options and eligibility. OSH Park charges by area and lots of three. AISLER needs a project-specific price. The harness favors lower mass and one-off serviceability. Discount five- or ten-board lots can favor the carrier on fleet material cost. Assembly, inspection, shipping and setup can reverse a material-only result.

## Assembly and 750 mAh replacement

| Fleet | Scenario | Harness labor h | Carrier labor h | Extra board freight USD | Carrier minus harness with labor and freight USD |
|---:|---|---:|---:|---:|---:|
| 1 | owned bench | 9.53 | 9.83 | 0 | 61.28 |
| 1 | repeat build | 19.07 | 19.33 | 15 | 84.28 |
| 1 | first spin | 36.60 | 39.80 | 40 | 325.28 |
| 5 | owned bench | 47.67 | 49.13 | 0 | 58.03 |
| 5 | repeat build | 95.33 | 96.67 | 15 | 113.03 |
| 5 | first spin | 183.00 | 191.00 | 40 | 658.03 |

The scenarios value labor at $0/$30/$70 per hour and shared assembly/test time at 8/16/32 hours per rover. The carrier avoids 44 rear crimps, gains 96 solder joints, and needs mounting and inspection. The first-spin case adds 2 hours per fleet. Timing has not been measured. Detailed prices, assumptions and break-even labor deltas appear in comparison.json.

| Variant | Fleet | Installed mass with donor 750 mAh, g | Material after pack replacement USD |
|---|---:|---:|---:|
| Harness | 1 | 1,061.87 / 1,546.67 / 2,047.56 | 977.81 / 1,212.73 / 1,913.35 |
| Harness | 5 | 1,061.87 / 1,546.67 / 2,047.56 | 3,771.17 / 4,427.63 / 6,392.87 |
| Carrier | 1 | 1,077.87 / 1,565.14 / 2,070.73 | 1,040.59 / 1,274.01 / 1,970.13 |
| Carrier | 5 | 1,077.87 / 1,565.14 / 2,070.73 | 3,830.70 / 4,485.66 / 6,441.40 |

Exactly one pack is installed. The donor 750 mAh pack is bundled in the purchased vehicle. Changing only the pack saves $22.39 per rover and a nominal 47 g. Its 35–80 g range is an assumption. Connector and balance-tap adaptation need separate evidence. The factory motor and servo stay in the glider, the removed stock RX/ESC is subtracted, and the 373.7307 g modeled enclosure appears once.

## Large connector and electrical limits

The 50-position D-sub screen assigns 46 individual contacts across all 14 wire junctions, preserving 35 distinct nets and four spares. The routed board replaces 13 of those junctions, carrying 44 populated positions on 13 keyed headers and leaving the raw-pack thermistor and CELL_N pair external. The D-sub has 92 solder cups and a single service disconnect. The selected one/five pairs with hoods cost $17.04/$78.53 versus $28.80/$129.64 for the 14 Micro-Fit pairs. Consumables and added fanout are estimated at $2/$7/$20 per rover plus labor. Unknown physical masses yield an added 15.74 / 59.85 / 148.32 g against the modular connectors. Cross-vendor hood fit, aggregate current, EMI, insulation and environmental performance remain open.

Each routed cavity has a declared allocation of at most 0.15 A. Multiple return connections share the GND tree. At 20 °C and 35 µm nominal foil, multiplying the full ground-tree length by its summed contact budgets gives a pessimistic copper-only voltage-drop screen of 0.457 V. Actual current paths, via/contact resistance, temperature and unintended parallel returns through external power grounds require measurements. No motor, solar, reserve-force, raw-pack, CSI or RF conductors were assigned to board copper. The charge link remains open. The external support boards and vehicle retain their outstanding power, stop, reserve, thermal and payload qualification gates.
