# GNSS 067 native property fixture contract

This private additive patch expands the existing tests without changing the test method count. The nominal mock uses the existing `system_cad.properties` shape with positive finite volume, three finite CoM components, a complete finite 3 × 3 central inertia matrix, validity, and ordered finite 2 × 3 bounds. The measured extents are derived from the bounds in production. If the report carries both, they must be coherent to floating-point precision. Do not spend the 0.002 mm acceptance tolerance on this internal consistency check. Reject booleans and nonnumeric entries as physical values. Keep the raw BREP and a safe diagnostic report for completed measurements that fail these checks.

Use the existing 0.002 mm Euclidean tolerance against the independently declared finish. The combined-axis negative fixture supplies consistent bounds and extents, and differs by only 0.0015 mm per axis in two axes. Its Euclidean error exceeds 0.002 mm. Other dimensional failures also keep bounds and measured extent coherent except the intentionally mismatched fixture.

The isolated 067 observation requires one valid connected native solid and the measured extent gate. Native property integrity is evidence for this observation. It does not establish strength. Bore, seat and web geometry may be cited as descriptor references and remain unmeasured. The mocked results do not establish actual dimensions or native success. Both archived and executing input verification and runtime verification precede native imports and measurement.

Do not apply this patch before the existing missing-module RED is preserved. No implementation, test run or native job was performed while preparing it.
