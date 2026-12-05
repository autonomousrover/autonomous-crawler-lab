# Complete rover alternatives

The comparison retains the 25 required assemblies and 89 interfaces in both variants. Each rover carries one Gens 2200 mAh pack in the main table. The reference purchases bare junction boards at the published OSH Park two-layer rate. All figures are research estimates in USD or grams.

| Rover | Fleet | Material purchase, low / nominal / high USD | Used materials USD | Installed mass per rover, low / nominal / high g |
|---|---:|---:|---:|---:|
| Harness | 1 | 1,000.20 / 1,235.12 / 1,935.74 | 888.54 | 1,113.87 / 1,593.67 / 2,094.56 |
| Harness | 5 | 3,883.12 / 4,539.58 / 6,504.82 | 4,418.56 | 1,113.87 / 1,593.67 / 2,094.56 |
| Carrier | 1 | 1,048.44 / 1,282.76 / 1,981.58 | 903.11 | 1,127.09 / 1,611.46 / 2,119.73 |
| Carrier | 5 | 3,919.03 / 4,578.49 / 6,547.73 | 4,499.25 | 1,127.09 / 1,611.46 / 2,119.73 |

Both fleets require one $184.72 Micro-Fit crimper under the purchase scenario. Actual shipping, tariffs, taxes, tooling already on hand, third-party assembly and lead time remain unquoted. The complete per-reference BOMs include bought-module contents and identify the parent that pays for them. The separate order files show actual lots and spares. Wire quantities count scheduled millimetres, while orders buy 30,480 mm spools.

## Paired differences

| Fleet | Shared matched purchase USD | Carrier minus harness purchase, low / nominal / high USD | Used-material delta USD | Installed mass delta, low / nominal / high g |
|---:|---:|---:|---:|---:|
| 1 | 1,215.71 | 42.24 / 47.64 / 51.84 | 8.59 / 14.57 / 20.02 | 5.78 / 17.79 / 32.60 |
| 5 | 4,375.90 | 5.91 / 38.91 / 72.91 | 50.81 / 80.69 / 107.93 | 5.78 / 17.79 / 32.60 |

Shared chassis, enclosure, electronics, installed raw-pack connector and identical unit assumptions cancel before propagating the differential ranges. The board adds laminate, copper, mask, solder and four standoffs with eight screws. It saves 880 mm of AWG24 wire. The wire-to-wire harness has lower installed mass throughout the paired interval.

## Bare-board vendor sensitivity

| Vendor | Fleet | Boards purchased | Board outlay USD | Whole carrier material USD | Carrier minus harness USD |
|---|---:|---:|---:|---:|---:|
| JLCPCB | 1 | 5 | 2.00 | 1,236.68 | 1.56 |
| PCBWay | 1 | 10 | 5.00 | 1,239.68 | 4.56 |
| OSH Park | 1 | 3 | 48.08 | 1,282.76 | 47.64 |
| AISLER | 1 | Unquoted | Unquoted | Unquoted | Unquoted |
| JLCPCB | 5 | 5 | 2.00 | 4,484.33 | -55.25 |
| PCBWay | 5 | 10 | 5.00 | 4,487.33 | -52.25 |
| OSH Park | 5 | 6 | 96.16 | 4,578.49 | 38.91 |
| AISLER | 5 | Unquoted | Unquoted | Unquoted | Unquoted |

The 94 × 66 mm outline fits the advertised 100 × 100 mm size ceiling. Promotions depend on the final finish, stackup, minimums, options and eligibility. OSH Park charges by area and lots of three. AISLER needs a project-specific price. The harness favors lower mass and one-off serviceability. Discount five- or ten-board lots can favor the carrier on fleet material cost. Assembly, inspection, shipping and setup can reverse a material-only result.

## Assembly and 750 mAh replacement

| Fleet | Scenario | Harness labor h | Carrier labor h | Extra board freight USD | Carrier minus harness with labor and freight USD |
|---:|---|---:|---:|---:|---:|
| 1 | owned bench | 9.53 | 9.83 | 0 | 47.64 |
| 1 | repeat build | 19.07 | 19.33 | 15 | 70.64 |
| 1 | first spin | 36.60 | 39.80 | 40 | 311.64 |
| 5 | owned bench | 47.67 | 49.13 | 0 | 38.91 |
| 5 | repeat build | 95.33 | 96.67 | 15 | 93.91 |
| 5 | first spin | 183.00 | 191.00 | 40 | 638.91 |

The scenarios value labor at $0/$30/$70 per hour and shared assembly/test time at 8/16/32 hours per rover. The carrier avoids 44 rear crimps, gains 96 solder joints, and needs mounting and inspection. The first-spin case adds 2 hours per fleet. Timing has not been measured. Detailed prices, assumptions and break-even labor deltas appear in comparison.json.

| Variant | Fleet | Installed mass with donor 750 mAh, g | Material after pack replacement USD |
|---|---:|---:|---:|
| Harness | 1 | 1,061.87 / 1,546.67 / 2,047.56 | 977.81 / 1,212.73 / 1,913.35 |
| Harness | 5 | 1,061.87 / 1,546.67 / 2,047.56 | 3,771.17 / 4,427.63 / 6,392.87 |
| Carrier | 1 | 1,075.09 / 1,564.46 / 2,072.73 | 1,026.05 / 1,260.37 / 1,959.19 |
| Carrier | 5 | 1,075.09 / 1,564.46 / 2,072.73 | 3,807.08 / 4,466.54 / 6,435.78 |

Exactly one pack is installed. The donor 750 mAh pack is bundled in the purchased vehicle. Changing only the pack saves $22.39 per rover and a nominal 47 g. Its 35–80 g range is an assumption. Connector and balance-tap adaptation need separate evidence. The factory motor and servo stay in the glider, the removed stock RX/ESC is subtracted, and the 373.7307 g modeled enclosure appears once.

## Large connector and electrical limits

The 50-position D-sub screen assigns 46 individual contacts across all 14 wire junctions, preserving 35 distinct nets and four spares. The routed board replaces 13 of those junctions, carrying 44 populated positions on 13 keyed headers and leaving the raw-pack thermistor and CELL_N pair external. The D-sub has 92 solder cups and a single service disconnect. The selected one/five pairs with hoods cost $17.04/$78.53 versus $28.80/$129.64 for the 14 Micro-Fit pairs. Consumables and added fanout are estimated at $2/$7/$20 per rover plus labor. Unknown physical masses yield an added 15.74 / 59.85 / 148.32 g against the modular connectors. Cross-vendor hood fit, aggregate current, EMI, insulation and environmental performance remain open.

Each routed cavity has a declared allocation of at most 0.15 A. Multiple return connections share the GND tree. At 20 °C and 35 µm nominal foil, multiplying the full ground-tree length by its summed contact budgets gives a pessimistic copper-only voltage-drop screen of 0.457 V. Actual current paths, via/contact resistance, temperature and unintended parallel returns through external power grounds require measurements. No motor, solar, reserve-force, raw-pack, CSI or RF conductors were assigned to board copper. The charge link remains open. The external support boards and vehicle retain their outstanding power, stop, reserve, thermal and payload qualification gates.
