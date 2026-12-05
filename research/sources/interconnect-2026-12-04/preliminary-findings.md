# Initial sourcing findings — not the final design decision

Observed 2026-12-04 from public manufacturer, distributor and fabricator pages. Search-index ages vary; these are observed listings, not binding stock reservations or checkout quotes. USD throughout. Source excerpts are preserved alongside this file.

## Does a PCB cost less than connectors?

Sometimes. A fabricated bare board can cost less than a collection of specialized interconnects, but a PCB still needs component attachment and typically external connectors. A fair comparison must preserve the same subsystem boundaries, required circuits, connection count and serviceability. Bare-board promotion pricing alone does not price a working assembly.

Illustrative four-position Micro-Fit 3.0 connection at the observed quantity-one loose-piece prices:

| Part | Quantity | Unit USD | Extended USD |
|---|---:|---:|---:|
| 0430250400 receptacle housing | 1 | 0.42 | 0.42 |
| 0430200400 plug housing | 1 | 0.68 | 0.68 |
| 0430300007 female contact | 4 | 0.20 | 0.80 |
| 0430310007 male contact | 4 | 0.23 | 0.92 |
| Complete wire-to-wire mating set | | | **2.82** |

Replacing one housing/contact side with the observed $1.45 0430450400 PCB header gives **$2.67**, excluding board, wire, solder, tools and labor. The saving in this example is only **$0.15 per interface**, not the full connector cost. Different net/harness layouts can remove more hardware, which must be demonstrated by the actual design. Reel/cut-tape parts can have different prices/minimum quantities and must be treated as separate procurement choices.

One observed 24-position board mating set is $6.79 header + $1.56 housing + 24×$0.20 loose socket contacts = **$13.15**, excluding board, wire and tools. This is a cost example, not a selected connector or a mixed-power/current approval. One large plug must still have adequate pin count, return paths, wire/current ratings and assembly fanout for the actual system.

Other observations: JST XHP-4 housing $0.10, B4B-XH-A header $0.17 before contacts; WAGO221-412 single splice $0.62. Neither is automatically interchangeable with a Micro-Fit assembly or a high-current battery connector. The listed Molex0640160201 hand tool is **$184.72 at quantity one**. Thus precrimped leads, tools already owned, hand labor and tooling amortization can dominate a one-rover comparison. Some superficially cheap precrimped leads are obsolete or unavailable in low quantity; the final BOM must check specific stock and packaging.

## PCB vendors and requirements

| Vendor | Observed public bare-board offer / service | Published manufacturing timing | Limits for our comparison |
|---|---|---|---|
| JLCPCB | Selected standard prototypes from $2/five boards; qualifying 100×100mm offer | As fast as24h under supported specifications/capacity | Gerber ZIP; specify stackup, finish, copper, drill and dimensions; shipping/assembly additional |
| PCBWay | Advertised $5/ten 1–2layer boards up to100×100mm | Promotion says2–3days; some pages advertise24h | Quote review required; shipping/assembly additional |
| OSH Park | $5/in² for a set of three standard two-layer boards | Ships within9–12calendar days | Area-based; copies in multiples of three; 1.6mm/1oz standard service |
| AISLER | US homepage observed starting$15.34; another product page says$16.49 | Homepage says one-day PCB service / two-day general project service | Use the actual project calculator; do not merge differing pages into a firm price or lead time |

Fabrication needs copper/mask/silkscreen, a valid outline and drill information. Assembly additionally needs a populated BOM and pick-and-place/centroid information, plus assembly instructions. Design-rule checks address geometry; they do not establish system safety or correct behavior.

OSH Park arithmetic from the published rate, before any optional services: 50×80mm => $31.00/three boards; 80×100mm => $62.00/three; 165×100mm => $127.88/three. A single needed board still requires purchasing the whole lot. The old165×100mm carrier is outside the common100×100mm promotion. Actual candidate sizes remain to be determined by layout.

Shipping, tax, tariff and actual assembly charges are unquoted. Final analysis must report them separately as quoted values or explicitly labeled scenarios, never imply the advertised fabrication price is landed system cost.

## Open-source design and breadboard software

Autodesk ended normal EAGLE access/support on2026-06-07. Its pre-acquisition perpetual-license exception is separate; EAGLE is not an open-source choice. Autodesk points users toward Fusion Electronics.

KiCad is GPLv3 and supports native schematic/layout/manufacturing output; it is the proposed authoritative CAD tool. Fritzing's source is GPLv3, and its documentation/part graphics use CC BY-SA3.0. Its native breadboard view serves human-readable assembly review. Current download listing: Fritzing1.0.8,2026-08-12. Tool installation/execution version must be captured later rather than assumed from this listing. The compiled download and freely available source distribution are different acquisition paths.

Fritzing's available simulation models do not cover the full rover. Use explicitly scoped ngspice/logic experiments for behavior, with Fritzing as the native wiring layout. A diagram cannot simulate ESP firmware, Wi-Fi/GNSS reception or unmodeled power circuits merely because their module images are present.

## Completeness concerns carried into the design

The latest inventory excludes the old REG2 converter and replaces it with the backup-power assembly. It also changes the older bench antenna and200mm camera cable to a compact active antenna/coax and500mm CSI cable. The new design must reconcile those revisions and add complete charger, BMS, reserve and battery interfaces. Exact child parts in custom power assemblies must be expanded rather than hidden in an inherited mass allowance. High-current paths remain external to solderless breadboard contacts.

The design proposal contains the full study scope and acceptance checklist. Layout implementation is pending the explicitly requested design review.
