# Low-volume connector and PCB sourcing

## Question
When does a connector harness or a custom junction PCB improve procurement cost, availability and installed mass for one or five complete solar rovers?

## Hypothesis
The protocol was committed before the full circuit and native layout work. Advertised prototype PCB prices can be smaller than the price of several connector assemblies, but a bare board price does not include its mating connectors, contacts, wires, tooling, assembly or delivered charges. Minimum lots and quantity breaks can change the first-unit and five-unit ordering. A complete comparison must retain solar, battery, protection, reserve, compute, sensing, drive, stop and service interfaces.

## Inputs and assumptions
The source packet is `research/sources/interconnect-2026-12-04/`, including the original request and approval, connector observations, manufacturer connector masses, core-part observations and follow-up manual/tool research. `configs/interconnect/requirements.json` defines 25 functions and 89 interface closure IDs independently of the final candidate. `market.json` separates observed offers from estimates, minimum displayed price quantities from verified ordering minimums, and stock observations from reservations. The complete installed circuit and its preliminary procurement are downstream stage 044 evidence; routed geometry and the final comparison belong to stage 046.

Manufacturer specifications, distributor observations, CAD calculations and engineering assumptions remain separate. No hardware was purchased or weighed. Prices were observed on 4 December 2026; some search-indexed listings were older. Shipping, tax, tariff, assembly and labor are unquoted. Some source records retain a cache digest without redistribution of the full source cache; dated links and concise observations do not establish future availability or a binding checkout quote.

## Procedure
Review manufacturer/distributor/fabricator sources, preserve dated observations and distinguish native media from generic multipin connections. The integer procurement engine groups exact MPNs, evaluates listed package increments and higher-quantity breaks, retains purchased spares, and separates shared tools from installed mass. Meaningful negative tests reject missing required assemblies, interfaces, contacts, prices and mass bases, including an omitted positive/data conductor hidden by a common ground. The Task 1 implementation and corrections were independently reviewed. Latest downstream data/economics covering execution passed 66 tests at the accepted stage 044 freeze; exact tool versions, source hashes and commands remain in that run's manifest.

## Observations and raw results
JLCPCB advertised qualifying standard prototype lots from $2/five boards; PCBWay advertised a qualifying $5/ten-board offer. Their advertised production times are manufacturing terms, not door-to-door delivery. OSH Park's standard two-layer service uses $5/in² for a set of three, so board area and lot count matter. AISLER pages showed differing starting prices/service descriptions; the project calculator is needed for a consistent quote. Actual routed dimensions and eligibility are evaluated in stage 046. Source URLs and dated terms are in `market.json` and `preliminary-findings.md`.

The early four-position Micro-Fit example costs $2.82 for complete wire-to-wire mating hardware versus $2.67 for header/housing/contacts excluding the PCB. Adding the advertised $2/five-board lot makes the latter $4.67 first-order outlay. At five connections the same examples are $12.80 and $14.77 including that board lot. These are illustrative historical quantity-break calculations, not the full rover or final routed quote. Manufacturer mating-hardware mass is 1.648 g versus 1.499 g before board, wire and strain relief. A small raw-board price alone therefore does not decide either complete cost or weight.

The reviewed circuit's preliminary complete procurement, before stage 046 geometry, is $1,223.12/$4,527.58 for harness at one/five rovers and $1,237.38/$4,465.83 for carrier. The $184.72 crimper is separate per fleet. Both alternatives include common custom power circuits and fanouts. These totals include minimum lots/spares and substantial estimates; they are purchase outlay rather than installed consumables or landed quotes. Final alternatives and uncertainty are in stage 046.

Autodesk EAGLE is proprietary and its announced retirement date was 7 June 2026; legacy perpetual-license exceptions do not make it open source. KiCad supplies the native schematic, PCB, DRC and fabrication workflow. Fritzing supplies an editable physical wiring review; ngspice supplies declared circuit experiments. A symbol or layout does not simulate complete Pi/ESP firmware, RF, converter behavior or motor heating. `tools-capabilities-followup.json` preserves the primary software sources; exact producing versions belong to each executed stage.

## Failures and exclusions
Reel/cut-tape contact pricing cannot be prorated into an unverified tiny order. One WAGO multiport splice joins its positions electrically and cannot represent several independent signals. A camera CSI cable and GNSS coax cannot become generic multipin wiring merely by allocating pins. The P126 barrel dimensions provide a mating candidate, not verified plug fit, polarity, sealing or strain relief. No automatic stock reservation, checkout quote or delivered lead time was obtained.

## Interpretation
The friend's statement can be true for raw materials in a qualifying prototype lot, but the complete rover requires an equivalent-scope comparison. First-unit cash, fleet quantity, assembly effort, tools already owned, serviceability and source uncertainty can favor different alternatives. Stage 046 supplies the routed comparison; none of these desktop results establishes a fabricated or autonomous rover.

## Limitations
Actual vendor ordering controls, freight, available production capacity, assembly time, received parts, installed mass, environmental retention and electrical qualification remain open. The selected battery's installed autonomous charging is not authorized by its manufacturer guide. Prior mission predictions are not measurements and were not silently recalibrated for the new detailed BOM.

## Next steps
Use stage 044's complete circuit, stage 045's physical fixture and bounded electrical failures, and stage 046's routed geometry to choose conditional bench alternatives. Obtain a compatible storage/charging design and measured whole-board load, shutdown, payload, thermal and stop behavior before autonomous acceptance.
