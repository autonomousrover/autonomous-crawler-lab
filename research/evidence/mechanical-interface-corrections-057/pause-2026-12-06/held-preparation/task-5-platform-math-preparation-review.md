# Independent Task 5 platform math preparation review

**Spec: FAIL. Quality: FAIL.** The bounded synthetic package needs another review after the limit comparisons and arithmetic handling are corrected. This verdict applies to preparation only.

## Critical

None identified.

## Important

1. **An exactly feasible contact and travel boundary can fail.** With supports `((0,0,0),(1,0,0),(0,1,0))`, a 12 N downward load at the first support, zero preload, rate 1 N/mm, compression travel 12 mm and extension travel 0 mm, direct statics gives reactions and deflections `(12,0,0)`. The solver yields `(12,-1.7763568394002505e-15,0)` and flags lift and droop on the second support. The direct comparisons in `vertical_spring_group` treat roundoff as real limit exceedance. Adopt a scale-aware boundary comparison, preserve the reported linear outputs, and verify both equality and resolved exceedance controls.
2. **Preload cancellation can yield a passing result that does not balance the applied load.** With supports at `(±1,±1,0)`, each preloaded at `1e17` N, a centered 1 N downward force, rate 1 N/mm and both travel limits `1e20` mm, expected total reactions are 0.25 N per support. The combined wrench loses the applied force while rounding the total increment. Reported reactions are all zero, the reconstructed force residual is -1 N and `passes=True`. Either retain the representable total reactions through separate projections and careful accumulation or reject unresolved equilibrium rather than emit a passing result.
3. **Nonzero capacities and travel can silently underflow.** Traction with normal force `1e-100` N and coefficient `1e-300` reports exact zero friction capacity. A wheel with torque `1e-100` Nm and radius `1e300` m likewise reports zero motoring capacity. With the centered square above, zero preload,  `1e-100` N downward, rate `1e300` N/mm and zero travel, positive per-support reactions `2.5e-101` N produce zero deflections and `passes=True`. Apply consistent representability checks to nonzero capacities and incremental travel, including any loss in the solve that affects equilibrium or the verdict.

## Minor

- A noniterable outer `support_points_mm` raises raw `TypeError` from the outer comprehension, while other malformed numeric collections get contextual `ValueError`. Normalize this input failure if the API intends a uniform validation contract.

## Sealed synthetic controls

- With an asymmetric support triangle `((4,7,2),(9,8,2),(6,12,2))`, a load at `(4,7,5)` with force `(2,-1,-24)` N and free couple `(-31,31,3)` Nmm, direct balance about the first support gives `A+B+C=24`, `B+5C=28` and `5B+2C=37`. The returned reactions agree with `B=129/23`, `C=103/23`, `A=24-B-C`. Nonuniform preload `(3,4,5)` at 2 N/mm gives displacement by reaction minus preload divided by rate, with the observed independent bottom and droop flags. The reconstructed normal residuals are below `6e-15` in their respective units.
- The independent grade-to-traction check uses 5 kg, gravity 10 m/s², grade `-π/6`, coefficient 0.1 and acceleration -2 m/s². Demand agrees with `-35+2.5√3` N. Brake limits `(6,4)` Nm and radii `(0.25,0.5)` m give 32 N available with friction coefficient 1. The directional comparison passes.
- The review inspected the complete two-file package and reused helper, and ran the sealed controls with Python 3.11. Inputs were invented. No actual study inputs, source code, frozen inputs or research records were edited by the reviewer. Actual Task 5 execution still awaits actual Task 4 production review.


## Re-review of the first revision

**Spec: FAIL. Quality: FAIL.** The revision fixes the original reproductions but introduces a false rejection in ordinary mixed force and moment equilibrium.

### Important

- **The residual gate rejects valid nearly symmetric load cases.** Use supports `((0,0,0),(3,0,0),(0,3,0))`, a centered force `(0,0,-12)` N at `(1,1,0)`, a free couple `(0.01,0,0)` Nmm, zero preload, 1 N/mm, compression travel 12 mm and extension travel 0 mm. Direct statics gives `(4+0.01/3,4,4-0.01/3)` N and all contact/travel limits are comfortably satisfied. The returned reactions agree, all per-point flags are false, and the Mx residual is `2.1337098754514727e-16` Nmm. The component-only relative threshold is `3.552713678800501e-17` Nmm, so the combined verdict fails despite normal cancellation error from reconstructing the moment of finite reactions. A free couple of 0.1 Nmm reproduces the same issue. Estimate the reconstruction error from the individual reaction moment terms, and retain an independent check against a lost applied component so the large-preload case still fails closed.

### Closed original controls

- The exact triangle boundary passes. Moving the load 1e-8 mm outward produces roughly 4e-8 N of lift with lift, bottom and droop correctly flagged. Raw reactions are retained in both cases.
- The large-preload cancellation and minimum subnormal force divided among supports both fail closed. Nonzero spring travel and nonzero friction, motoring and braking capacities that underflow each produce contextual `ValueError`. A noniterable outer support collection now produces contextual `ValueError`.
- Rechecked using the isolated Python 3.11 runtime. The candidate matches module hash `7b914bf736f90d682162e2c3a5ed86facc9af95a7e13dd576de8fec443963efe` and test hash `01ae8f698fb311f87a93600b661adbc883fb87aa865620fae1055ffba46f6a41`. No study data or source files were changed during re-review.


## Re-review of the second revision

**Spec: PASS. Quality: PASS.** No open Critical, Important or Minor findings in this bounded synthetic preparation.

- The 0.01 and 0.1 Nmm mixed-load regressions pass. An independent oblique triangle with simultaneous small couples of both signs agrees with direct force and moment balance and passes. The reconstruction allowance uses each component's reaction terms, in its own units.
- The lost-force control and an independent lost My control with large residual reaction terms both fail closed. A completely lost nonzero component leaves a residual equal to the target magnitude. If that residual exceeds the roundoff allowance the first check rejects it. If it fits within the allowance, the resolution check rejects it.
- Independent exact contact and travel equality and resolved lift, bottom and droop all classify correctly. The original arithmetic underflow and malformed-input regressions remain covered.
- In the isolated Python 3.11 runtime, all 20 platform tests and all 24 reviewed load-math tests passed. Verified module hash `4c009e0cf56d23a5cb74f6c3fe1bdc3a25a7ea826f3825789837b78806373aae`, test hash `51a9b37c3510fdb13ed24bfae9dccbca6daffc415bfd65fb3f119130e1607d31`, and unchanged helper hash `af83005a26bd0d3d4258fc3aea7b61142596ca604a2dc1600db242743fefa94e`.

Actual Task 5 execution still awaits actual Task 4 production review.
