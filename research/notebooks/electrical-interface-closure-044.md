# Complete solar-rover schematic and physical interfaces

## Question
Are the current solar rover's required assemblies, support circuits, source/return paths, native media and service interfaces represented in a reconciled electrical design and complete preliminary BOM?

## Hypothesis
The preregistered protocol required independent coverage of 25 functions and 89 interface closure IDs, complete support components and real native pin/footprint identities. A common ground could not stand in for a missing power, data or control conductor. Native export equality, exact reviewed ERC dispositions and explicit source assumptions were required. Passing the desktop checks would establish the stated candidate's representation, not physical capability or safe operation.

## Inputs and assumptions
The accepted circuit-producing source is `1bad75fd1d3c325ec945092d500d7b6dd06c1e3c`; native evidence is committed at `35f8ce6a70b7d1eaeef00d616c2e514f55963162`, under `results/interconnect-schematic/run-09/`. Canonical model, independent requirements, market, construction, protocol and exact endpoint/operating-envelope registers are under `configs/interconnect/`. Full custom support circuits and manufacturer sources are represented; the candidate is ESP32 primary, Wi-Fi plus GNSS, with externally switched secondary Pi and native camera FPC/coax.

The one installed battery is a bench/mass/interface candidate. The Gens guide excludes unattended charging in the installed model, so JP201 remains physically open. Nominal board dimensions and most custom-board masses/fabrication prices are provisional at this stage. Measured values, manufacturer specifications, distributor observations and engineering allocations are separate. A current allocation is not proof of a connector, copper trace or motor's real capability.

## Procedure
Generate both complete hierarchical KiCad projects from committed canonical inputs and local libraries. Independently check required support values/pins, electrical paths, native MPN/value/footprint/NC identity and actual numbered footprint pads. Derive physical wire/mate routes from actual endpoints, documented module copper and purchased cable paths. Require an exact named allocation for every physical endpoint/context and every ordered functional endpoint/segment. Negative controls remove or substitute meaningful parts, pins, wires and contexts. Commit source before full native execution; preserve previous failed candidates.

KiCad CLI 10.0.8 ran in the pinned official Linux image. Run 09 executed on 5 December 2026 from 03:05:05 to 03:05:17 UTC. The manifest stores exact commands, runtime digest, 83 committed input hashes and 65 output hashes. Latest covering tests passed 33 schematic tests and 66 data/economics tests. All input/output hashes and emitted paths were independently verified. Poppler 26.11.0 render hashes confirmed all 40 sheets match the inspected drawings. A rendered drawing is distinct from the separately recorded actual browser screenshot.

## Observations and raw results
Each variant has 20 sheets, 25 required functions, 89 closures, 77 electrical interfaces, 170 functional conductor paths, 182 mated cavity rows and 159 wire-cut rows. Harness has 434 native references and 1,656 connected pins; carrier has 435 and 1,700. Both preserve 123 specific deliberate opens, with zero native field/pin/net/NC differences. The footprint audit reconciles 380 assignments. The combined physical schedule covers 429 distinct endpoint pairs, 215 physical context/net assignments and 239 functional segment-net assignments.

Both raw ERC commands exit 5, each with one error and two warnings. Three exact BQ25798 pin-to-pin findings have independently reviewed source-specific dispositions: unused ACDRV2 tied to ground in the selected input configuration and the two shared bidirectional battery-port pins. There are zero unexplained or missing dispositions. This is not a claim of a raw zero-finding ERC report.

The physical graph uses dedicated power returns, actual OEM mates/splices, six splice sleeves, a passive JR splitter with independent steering/throttle signals, socketed ESP fanout and a supported Pi header fanout. The provisional balance connection uses only the midpoint vehicle cavity; outer cavities are unwired, so it cannot bypass the opened main power pair. Exact delivered cavity order still needs verification. Pack FET orientation, force/Kelvin separation, stop contact minimum load and source-specific sense/force allocations passed independent desktop review. Eleven service-source probes retain real Pi/ESP USB/header power paths and identify the physical disconnections needed; the design does not pretend those ports are electrically absent.

Preliminary complete material purchase outlay is $1,223.12/$4,527.58 for harness at one/five rovers and $1,237.38/$4,465.83 for carrier. Estimated installed mass is 1,585.67 g and 1,584.34 g, with broad intervals around 1.1–2.1 kg. The crimper is $184.72 separately per fleet; delivered and assembly costs are unquoted. Full reference BOMs, stock/package/spare accounting and mass bases accompany each population. Stage 046 replaces the carrier's provisional geometry and final accounting.

## Failures and exclusions
Runs 01–08 remain preserved with their rejection reasons. Earlier review found and corrected a main-disconnect bypass, reversed auxiliary FET, missing power returns, fictitious local copper, incomplete OEM terminations/service power paths, inadequate stop sensing, inconsistent wire mass, missing splice insulation and misleading operating labels. The accepted schedule now distinguishes each application's sensing current from shared force-wire allocations and rejects unknown contexts or same-net endpoint substitutions.

The discarded BQ33100/5 V startup arrangement cannot meet its guaranteed 5.5 V startup threshold. The selected LTC3350 charger-only topology retains separate discharge circuitry. The 9.9405 s deadline requires 59.64 J at 6 W. A 12.6 F aged bank between nominal 4.86 and 4.025 V provides 35.05 J at the assumed 75% conversion efficiency before ESR/standby; the adverse ready/cutoff corner provides about 20.2 J and can fail even a 30 J task. Readiness may also be unreachable at adverse charge-target/supervisor tolerances. Stage 045 tests these limits rather than requiring every case to succeed.

The maintained stop sensing model consumes 0.244–0.428 Wh/day before conversion losses, including wetting, translation and logic pull-down. The increment relative to a baseline already counting R703 is smaller and is labeled separately. These new losses are not in prior mission energy traces. Motor stall/current, inductive interruption, actual reserve operation and whole-board power remain unmeasured.

## Interpretation
The complete candidate now passes the declared native/design-schedule acceptance criteria and is suitable as the frozen input to the breadboard and junction studies. Electrical completeness within those boundaries is distinct from qualified power boards, operational charging, mechanical fit, drivetrain payload or autonomous acceptance.

## Limitations
The carrier routes external interfaces; it is not a validated motor-stop or protection circuit. Common custom power boards still require physical layout, stability, thermal, transient and assembly work. Actual pack polarity/mating, cell behavior, sensor fault coverage, source isolation, OS shutdown duration, current profiles and installed mass require later measurement. The existing mission simulations retain their original assumptions and do not establish performance of this new detailed candidate.

## Next steps
Use the accepted run 09 source for stage 045's genuine native fixture and bounded analog/lifecycle tests, retaining failures and unsupported behavior. Constrain stage 046 routing with those findings, then publish complete alternatives, native artifacts and source-linked MCP records while retaining pending hardware/system gates.
