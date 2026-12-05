# Mechanical R2 integration

[Open the assembly viewer](../web/mechanical-r2/index.html) · [Study registration](../research/notebooks/mechanical-system-cad-052.md) · [Reviewed local trays](../results/mechanical-r2/051-run-01/) · [Preserved earlier trial](../results/mechanical-r2/048-run-01/)

The R2 design retains the solar rover’s wheels, chassis, folding camera mast, antenna and native P126 roof panel. The enclosure measures 310 × 210 × 210 mm before exterior accessories. One Gens ace GEA352S60X6GT pack supplies the shared 2S system. Its selected capacity is 3500 mAh, or 25.9 Wh at 7.4 V nominal. The tray reserves the supplier upper body dimensions of 111 × 37 × 24 mm and supports the factory 120 mm main leads and 65 mm balance leads. **JP201 stays open.** Pack connector gender, pin order and charging limits require confirmation.

## How the equipment comes out

The three layers place the downward-facing power equipment behind the removable floor, the passive interconnect in the middle and the upper trays under the roof. The lower chassis and floor separate at five donor contacts. The individual equipment trays connect to the stationary loom through sockets on supported FR4 strips. The wiring remains in the carrier as the populated tray moves away. The fourteen field units comprise the pack tray, ESC, GNSS and eleven PCBs. The connector holders and controls share a passive carrier. Servicing an individual holder requires bench access.

The [routing design](../experiments/mechanical_r2_routing.py) records insulated straight and curved sections for each conductor, its termination allowance, stock family and cut length. The 159 released cuts retain their identities. The receiver lead releases as a complete unit. The pack moves with its own leads after both mates are unplugged. At the roof, a hatch gives access to the CSI latch and a draw slide retracts the ribbon tip 14 mm. The 500 mm camera ribbon stays with the roof, and the 200 mm coax stays with the GNSS and antenna carrier. The PV plug releases axially from the fixed jack. Its 5 mm mating depth is a conditional spatial reservation. Inspect the separate 9 mm full-insertion diagnostic and confirm dimensions and contact on the delivered pair. The 16 mm ribbon width is provisional. A 1.5 mm relief in the PCB9 tray stanchion leaves a 6.5 mm section requiring a strength check.

The docking revision changes PCB drills and connector mounting. The [3111-2 pin drawing](../research/sources/mechanical-r2-integration-2026-12-05/raw/millmax-pins-catalog-page23.pdf) gives a 7.62 mm shaft and a 0.508 mm shoulder. The total projection from the board face is 8.128 mm. The [6116 socket drawing](../research/sources/mechanical-r2-integration-2026-12-05/raw/millmax-6116-drawing.pdf) supplies dimensions and typical single-contact forces. The PV return uses a [3305 solder-mount receptacle](../research/sources/mechanical-r2-system-2026-12-05/millmax-3305.pdf) and an adjacent land for the larger conductor. Verify swage tooling, socket retention, alignment, array force, solder joints, current and temperature before building populated assemblies. Isolate power before any release.

## Insulation and bus stock

The [sheet schedule](../research/sources/mechanical-r2-system-2026-12-05/sheet-stock.json) retains the 051 finished dimensions. One [Custominsul yellow fiberglass epoxy sheet](https://custominsul.com/products/g10-fr4-fiberglass-sheet-335x300mm/?variant=49455751299354) supplies the 80 × 29 × 0.50 mm MECH9 barrier. Its supplier variant replaces the unidentified 201-2-300 stock. The listing displayed USD 28.44 for the whole blank with an expired price-validity date. Density and thickness tolerance require confirmation. One [Takachi C-3](https://www.takachi-el.co.jp/products/C) C1100P-1/4H plate supplies all three 80 × 5 × 0.50 mm MECH10 strips. The 200 × 100 mm plate has a manufacturer list price of JPY 1,430. The [Aurubis Cu-ETP reference](../research/sources/mechanical-r2-system-2026-12-05/aurubis-c11000.pdf) supplies a comparable-alloy density of 8.9 g/cm³ for estimating finished strip mass. Obtain quotes and inspect actual blanks, edges and insulation before assembly.

## Reading the run

The [frozen protocol](../configs/mechanical-r2/protocol.json) and [guarded runner](../experiments/mechanical_r2_system_run.py) identify the input revision and required toolchain. The [run directory](../results/mechanical-r2/052-run-01/) is generated on the host after source freeze. Consult its manifest for execution status, input hashes and output hashes. The following are study questions. Their answers are recorded in the case reports when execution completes.

| Case | Question |
| --- | --- |
| Selected assembly | Do the finished surfaces support each mount, contain the components and preserve the 2 mm gap between distinct equipment groups? Are solids valid and free of unintended overlaps greater than 0.000001 mm³, including after STEP reimport? |
| Supplier and print tolerance | Can the design tolerate opposing 0.5 mm print errors? An unfinished 5.7 mm hex pocket can close to 4.7 mm around a 5.5 mm nut. |
| Wired service | Can the floor, battery, roof and individual equipment units move through their sampled release paths with their actual attached parts? |
| Old enclosure | What protrudes or collides if the same population is placed in the original base, lid and tray geometry? |
| Commercial enclosure | What interferes with the Hammond 1554VB2GY cavity and bosses? This is a conservative drawing-based reconstruction. |
| Larger pack | What conflicts occur with the 143 × 50 × 24 mm adverse 4000 mAh body and its different connector? |

The full case files retain failed checks. The unit schedule partitions the installed objects into 18 service units and links individual compressed STEP files. The part schedule links custom STEP files, printed STLs, dimensioned plan and elevation projections, and feature descriptors in installed coordinates. The viewer’s exploded spacing and section plane are inspection controls. The actual release motions are in the service report. The native properties file contains volume, centre and central volume inertia for each modeled item in enclosure coordinates. For uniform material, multiply volume inertia in mm⁵ by density in g/mm³ to obtain g mm². Purchased devices and vendor compounds require independent mass and centre estimates.

## Limits before fabrication

The donor vehicle, its installed mounting points, reachable terminals and suspension travel require measurement. Boards represent component capacity and proposed mounting features. Electrical layout, isolation and thermal limits remain open. Use measured finished bores, shoulders, nut pockets and docking positions. Gauge the assembled contact arrays and verify their force against the carrier and board supports. Check pack retention, cable flex and connector disengagement on a bench. Loaded stability, impact, vibration, weather resistance and safe charging require separate evidence. The modeled study grants no physical qualification.

