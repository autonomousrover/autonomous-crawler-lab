# Task 5 synthetic load math preparation review

## Spec compliance

Needs fixes. The change covers the requested synthetic-only APIs. Three reproduced cases violate translation invariance, the support-edge rule, or the full-rank restraint requirement. The production gate and Task 5 project analysis are outside this review.

## Important findings

1. `experiments/mechanical_r2_load_math.py:140` derives inertia from the rounded world-coordinate center. Two 1 g point masses at x = 0 and 2 mm give Iyy = Izz = 2 g mm². Translating the same geometry to x = 1e16 and 1e16 + 2 mm gives 4 g mm². Calculate the centroid and parallel-axis shifts in a local frame and translate the reported center back afterward.
2. `experiments/mechanical_r2_load_math.py:193` forms margins by dividing the global moment and subtracting a bound. A vertical 3 N load at x = 0.7 mm with X bounds (−1, 0.7) and Y bounds (−1, 1) returns `stable=True` at the exact high edge. The reported high margin is 1.11e−16 mm. Evaluate edge-relative moments or apply a scale-aware classification near the boundary.
3. `experiments/mechanical_r2_load_math.py:262` centers points after rounding the group centroid in world coordinates. With t = 1e16 mm and points (t + d, d, 0) for d in (0, 2, 6), a pure couple (1, 1, 0) N mm runs through the exact restraint line and is unsupported. The function accepts it and returns demands reconstructing 1.5 N of net normal force and a (5, −5, 0) N mm couple. Center the points locally and transport the wrench in that same frame. The old solver also returns (3.2, −0.4, 2.0) N instead of (6, 0, 0) N for a valid translated three-point group at (t, 0, 0), (t, 2, 0), (t + 2, 0, 0) loaded with 6 N normal force at the first point.

## Checks that passed

- `experiments/mechanical_r2_load_math.py:87` validates finite, symmetric tensors with scaled positive-semidefiniteness and principal-moment triangle checks. The separate second-moment tensor checks the triangle inequalities without an eigensolver. `rotate_inertia` maps local to output axes with R I Rᵀ.
- The two unit masses at ±(1, 2, 3) mm return diagonal moments (26, 20, 10) and off-diagonals Ixy = −4, Ixz = −6, Iyz = −12 g mm².
- A coupled restraint group at (1, 2, 3), (2, −3, 1), (−3, 1, −4) mm with force (3, 6, 9) N and couple (56, −25, −7) N mm gives forces (−4, −3, 8), (3, 2, −1), (4, 7, 2) N within floating-point roundoff.
- `experiments/mechanical_r2_load_math.py:149` uses gravity minus frame acceleration and converts grams to kilograms. Resultants retain applied couples and lever cross force in N mm. The center-load and cantilever closed forms and N/mm² stress convention agree with the analytical fixtures in `tests/test_mechanical_r2_load_math.py:121`.
- The implementer reported 19 passing synthetic fixtures. This review ran only the targeted probes above.

## Task quality

Needs fixes. Coordinate translation currently changes local physical quantities and can turn a singular restraint or an edge load into an accepted case.

## Re-review

Spec compliance approved for synthetic preparation. Local coordinates now preserve the analytical inertia and the supported bolt forces under translation. The collinear bolt arrangement rejects the unsupported torque at both origins.

The first edge-relative revision fixed the direct 0.7 mm edge case. It still classified two coupled cases as stable. A load from (0.2, 0, 0.6) mm with force (3, 0, −3) N yielded a center of pressure at the 0.8 mm upper edge and a tiny positive margin. The exactly representable binary control uses a = 2⁻²⁷, point (0, 0, 1 + a) mm, force (−(1 − a), 0, −1) N and free couple (0, 1, 0) N mm. Its exact pressure coordinate is a², at the chosen upper edge. Both controls now give a zero margin and `stable=False`. The solver uses separate moment terms and a four-ULP classification allowance at the edge-term or span-moment scale.

Independent verification on the final sources checked all three edge cases, translated inertia, bolt force and moment conservation, and rejection of unsupported torque. A simultaneous pitch and roll case with applied tangential forces and free couples also returned the analytical center of pressure (12.8, −1.5) mm and aggregate reaction sums in both axes. The implementer reported 24 passing synthetic fixtures.

Task quality approved. No Critical or Important findings remain in the synthetic preparation. This verdict is scoped to the held helpers and fixtures.
