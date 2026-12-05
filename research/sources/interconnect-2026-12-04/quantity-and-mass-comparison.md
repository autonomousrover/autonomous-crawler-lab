# Quantity-one and five-unit examples

These calculations refine the initial sourcing examples with quantity breaks and manufacturer connector masses. They do not select the final rover topology. USD public-listing prices; delivery, tax, tariff, wire, labor and assembly remain separate. Source observations are in connector-price-observations.json and manufacturer-connector-masses.json.

## Four-position Micro-Fit connection

| Example | One connection | Five connections, one combined parts order |
|---|---:|---:|
| Complete wire-to-wire mating hardware | $2.82 | $12.80 total / $2.56 each |
| PCB header + mating housing + contacts, excluding PCB | $2.67 | $12.77 total / $2.554 each |
| Above PCB mating hardware + advertised $2/five-board lot | $4.67 outlay | $14.77 total / $2.954 each |

For five connections the socket and pin orders contain20contacts each, which receive the observed10-piece pricing; the five housings/headers each remain below their10-piece price break. No contact or housing is silently omitted. This is a small example, not a full-rover cost estimate. Whole-system harness simplification and assembly labor may matter more than these connector differences.

The manufacturer net mass is **1.648g** for the wire-to-wire set and **1.499g** for the PCB mating set excluding the board. This saves only **0.149g** before counting board and wire changes. A24-position PCB mating set is **7.590g**, compared with **8.994g** for six4-position sets. None of these masses includes wire, PCB or strain relief.

## Other procurement examples

- A four-wire JST board-to-board link using two XHP-4 housings, two B4B-XH-A headers and four152.4mm ASXHSXH22K152 double-ended precrimped leads costs **$3.78** for one link or **$15.93** for five links at the observed quantity breaks. It avoids buying a crimp tool for those leads. It is a different connection arrangement from the single Micro-Fit boundary above and must not be treated as a current-rating-equivalent drop-in.
- Four independent WAGO221-412 splices cost **$2.48** for one four-wire junction or **$10.52** for five. A single multiport lever splice joins its positions electrically; it is not a multipin signal connector. Four independent circuits need four independent splice units. Vehicle retention/strain relief and mass remain to be evaluated.
- The observed cut-tape JST contact listing begins its price table at100pieces/$5.79. This is an observed displayed price quantity, not verified permission to order fewer; ordering controls still need checking. Do not price a single prototype using only four contacts at a reel-rate price.
- The matched Molex0640160201 hand tool is listed at$184.72 at quantity one. Compare tools-already-owned, new-tool purchase and available precrimped lead scenarios separately. Tool and spare mass do not belong in installed vehicle mass.

## Solar input is a specific interface

The retained P126 manufacturer drawing, revisionR3C approved2026-08-07, identifies wireW017,22AWG and an **M3511** connector. The factory detail gives **292±10mm** measured assembled wire length; an older search-indexed drawing uses260±10mm. Do not silently combine different revision dimensions or treat the existing CAD model as a received-hardware measurement.

Manufacturer catalog references identify the panel output as a3.5×1.1mm plug. A DigiKey dimensional mating candidate, Tensility**10-02875**, is a3.5mmOD/1.1mmID jack-to-wire cable listed at**$4.74** for one. Thread/seal engagement, actual plug fit, polarity, current and installed strain relief remain unverified; matching diameters alone does not establish compatibility. It is not a selected production connection.

The GNSS RF connection and camera CSI cable also have specific interface requirements. A universal multiway junction cannot be assumed to replace their coaxial/FPC connections merely by allocating pins. The full schematic and harness schedule must preserve their actual interfaces.

## Next dependent work

After approval of the study proposal, reconcile all subsystem interfaces into the full schematic and derive actual harness lengths, board size, connector counts and custom-board support parts. Only then can these source observations become complete alternative-specific BOMs and vehicle mass/cost totals. Layout approval is still pending; this file records independently completed sourcing work.
