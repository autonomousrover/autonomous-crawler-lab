# Isolate full solar load from mount and tire interference

## Question
With full CAD mass and inertia unchanged, how much of018 motion failure is caused by payload collision geometry?

## Hypothesis
The preregistered source is [configs/solar/dynamics-isolation-protocol.json](../../configs/solar/dynamics-isolation-protocol.json) at `e06de7b5aed5f8b553662affc2f1da40fb80e6ff`. Predicted outcomes, all case parameters and acceptance criteria were committed before execution. Later controls and trace corrections have their own registered stages. No numerical result establishes physical acceptance.

## Inputs and assumptions
The [147-row component inventory](../../configs/solar/inventory.csv) gives row-total masses in grams, quantities, inclusion scopes, source links and estimate bases. The base rover excludes the battery and complete payload; each is counted once. Read the [original plan](../../notes/solar-plan.md) and [primary-source findings](../../research/sources/solar-2026-12-02/findings.md). Most assembly masses are allocations. Sensitivity ranges are not measured tolerances or confidence intervals.

## Procedure
[Execution manifest](../../results/solar-dynamics-isolated/run-manifest.json) records the producing command, source/input/output hashes and applicable versions. Registered cases ran after their input freeze.

- Python 3.11.15 — Producing model / plotting / native CAD runtime
- NumPy 2.4.6 — Producing model / plotting / native CAD runtime
- Matplotlib 3.11.2 — Producing model / plotting / native CAD runtime
- MuJoCo 4.0.1 — Producing model / plotting / native CAD runtime
- Three.js 0.187.0 — Later interactive native geometry / recorded-data visualization; not simulation engine

Screenshots were captured later from the committed viewer source in the capture metadata. Capture versions do not replace the original execution versions.

## Observations and raw results
All 148 counterfactual cases retain the full CAD mass, CG and inertia while disabling payload collisions. Corrected totals: 36 gates met, 112 failed. With a 600g base, nominal P126 travels 1.454m on level ground and 1.434m over a 10mm obstacle; representative hills and larger obstacles fail. This is a diagnostic control, not a fitted design.

![Result figure](../../results/solar-dynamics-isolated/dynamics.svg)

![Actual browser screenshot](../../results/visual-captures-solar-20261202/mass-only-obstacle.jpg)

[Capture provenance](../../results/visual-captures-solar-20261202/capture-manifest.json). Native exports, raw traces, case outcomes and hashes are registered as artifacts.

## Failures and exclusions
Every executed case remains available. Unknown OEM charging limits, low-light recovery and capacitor-manager startup remain open gates. Old enclosure controls fail. The [native CAD audit](../../notes/solar-packaging.md) distinguishes compound boolean artifacts from confirmed P105 and service conflicts. The [independent motion review](../../notes/solar-dynamics-review.md) identifies wheel interference and seven original cross-slope false passes. Use the [corrected trace classifications](../../results/solar-adjudication/adjudicated-summary.json) for published motion claims. Original summaries remain unchanged.

## Interpretation
The [integrated decision](../../notes/solar-feasibility.md) separates energy, protected power, packaging and motion findings. Full-geometry motion is interference-limited. Mass-only controls keep the complete mass and inertia but disable payload contacts, so they do not establish a collision-free installation. Hypothetical charging and sleep schedules do not prove physical energy autonomy.

## Limitations
Actual hardware, torque, traction, route, solar generation and compute demand remain unmeasured. Native panel geometry differs from board envelope proxies. Supplier cables are unrouted. Printed mass uses declared material density; group inertia uses cuboid approximations. Battery limits, protection settings, reserve cold start, mount strength, thermal behavior, EMC, weather sealing and backfeed need circuit and bench qualification.

## Next steps
Measure the actual rover, battery and route. Resolve the charge profile, reserve bias, collision-free mounts, thermal behavior and protection ratings in new registered revisions. No physical system acceptance is claimed.
