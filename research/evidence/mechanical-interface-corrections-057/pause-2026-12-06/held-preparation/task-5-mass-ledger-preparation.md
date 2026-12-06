# Task 5 synthetic mass ledger preparation

The ledger and test module are held untracked in the lab worktree. Its HEAD during verification was `cadf6b8cc3662c7b6d412e3f50433976e0af8023`. All examples use invented geometry and mass evidence. Task 5 project configuration and execution await root's Task 4 production review.

| File | SHA-256 |
| --- | --- |
| [Mass ledger](../../experiments/mechanical_r2_mass_ledger.py) | `f69a49b08c9162ea18cbc1dd9df21978ec1e48c8ef6a1ef62648198eec2fc6fe` |
| [Synthetic tests](../../tests/test_mechanical_r2_mass_ledger.py) | `1100ee8c8f9942eb4ddee5ef078b0cf73bcf546aa802111f6ab27f681f942bb2` |
| [Reviewed load math dependency](../../experiments/mechanical_r2_load_math.py) | `af83005a26bd0d3d4258fc3aea7b61142596ca604a2dc1600db242743fefa94e` |

## API

| Input or result | Contract |
| --- | --- |
| `allocate_mass(instances, owners, classifications, *, included=(), required_unique_items=())` | The input map keys are exact introduced geometry labels. Each native record supplies `valid=True`, positive net `volume_mm3`, finite `com_mm`, and physically valid `central_inertia_mm5` in common enclosure axes. Supply each geometry label exactly once via an allocation or named exclusion. Invalid geometry, ambiguous ownership or missing evidence raises `ValueError`. |
| `Owner(budget_id, reference, mpn, source, evidence, scope, row_total_g=None, density_g_cm3=None, unique_item=None)` | Give exactly one mass basis as `Scenarios(low, nominal, high)` with strictly positive and ordered values. Scope is `payload` or `donor`. MPN accepts an explicit identity for a fabricated item. Source and evidence classification are supplied by the caller and preserved. Scenarios are engineering cases. |
| `Allocation(label, owner, share=None)` | The owner may be a budget ID, primary reference or included reference. For row mass, supply positive shares summing within absolute `1e-12` of one. Shares are normalized by their sum. For density, omit shares. Mass is density × net volume ÷ 1000, since one cm³ is 1000 mm³. The central tensor is the full native tensor times allocated g/mm³. |
| `IncludedReference(reference, parent)` | Record an alias or included child against the parent reference or budget. Chains resolve to one owner. A reference also assigned to a separate budget, a cycle or an unknown parent raises. Apply this explicitly when purchase evidence includes attached leads or children. Duplicate `unique_item` keys raise across the ledger and each `required_unique_items` key must appear once. Label every competing owner of a physically unique item with the same explicit key. |
| `Exclusion(label, disposition, reason)` | Supply `geometry_only`, `raw_stock`, or `replaced`, with a nonempty reason. A separately fabricated metal item requires its own native label and owner. A fused native parent may include rib volume without allocating a second mass to the rib proxy. |
| `native_volume_allocations(owner, instances)` | Opt-in helper for normalized net-volume shares within an explicit label subset. Justify uniform spatial weighting for the row before using it. |
| `reconcile_row_total(quantity, unit_mass_g, row_total_g)` | Compare positive installed quantity times unit mass against each supplied row-total scenario using relative tolerance `1e-12`. Return the supplied row total on success. The caller invokes this explicitly when independent quantity and unit-mass evidence exists. |
| `MassLedger` | Output retains original owner, reference, allocation and exclusion records plus resolved label-to-budget IDs. Each scenario contains `by_label`, `by_owner`, `payload`, `donor` and `whole`. An absent scope is `None`. Whole and scope aggregates consume per-label masses via the reviewed `aggregate_mass`. Masses are g, centers mm, and full central tensors g mm². |

The caller supplies the native geometry selection, evidence, reference links, unique-item keys and scope. The ledger has no file reader or CLI. It performs no CAD, FEM, dynamics, or load-reaction calculations and makes no project mass, fit or qualification claim. Production configuration, weighing and reconciliation remain Task 5 work.

## Verification

- `python3 -B -m unittest discover -s tests -p 'test_mechanical_r2_mass_ledger.py' -v` passed all 11 tests with Python 3.15.2. The tests first failed at the absent-module guard before production code existed. The first implementation run exposed an incorrect analytic Z moment in the rotated-tensor fixture. The corrected expectation adds three 50 g mm² intrinsic terms to two 25 g mm² parallel-axis terms.
- `python3 -B -m unittest discover -s tests -p 'test_mechanical_r2_load_math.py' -v` passed all 24 tests with Python 3.15.2.

## Review fixes held for re-review

The positive-volume validator now requires the central second-moment matrix `trace(I)/2 · identity − I` to have every eigenvalue greater than `1e-12` times the largest absolute inertia entry. It checks the scale-normalized matrix with a tolerance shift and an LDLᵀ factorization. Positive-volume geometry with thickness unresolved at that precision raises. The reviewed aggregate validator still supplies the finite, symmetric, physical tensor checks. Each row owner now reconciles the sum of its allocated masses with the original row total at relative tolerance `1e-12` in all three scenarios. Malformed classifications raise `ValueError` before field access. The accepted record types are `Allocation` and `Exclusion`.

The three added fixtures initially produced six assertion failures and two unexpected `AttributeError`s. Degenerate and nearly planar tensors passed, a subnormal split overran the nominal budget, and a counterfeit stock record installed mass. After the fixes, both commands returned zero under Python 3.15.2. Output hashes cover merged stdout and stderr with only the duration in the unittest summary replaced by `<elapsed>`.

| Command | Result | Output SHA-256 |
| --- | --- | --- |
| `python3 -B -m unittest discover -s tests -p 'test_mechanical_r2_mass_ledger.py' -v` | 14 passed | `d3b1507d924aace7c9d3c11f0267e2f4492a0392691af43e22498e69ad2fddf7` |
| `python3 -B -m unittest discover -s tests -p 'test_mechanical_r2_load_math.py' -v` | 24 passed | `42d0437a49a7c174f1f2c63cfdec5ccfd2b47baaf0808ab8af276d5979908f15` |

| File | Revised SHA-256 |
| --- | --- |
| `experiments/mechanical_r2_mass_ledger.py` | `5025ecc66b7bc7b79b2298e7b83d393ced26f364623e1560f82f5626cea053b8` |
| `tests/test_mechanical_r2_mass_ledger.py` | `0af7690dd90d7353286623735f0f2fc1acaddf4569c1c9cc650bfc93a924fc2b` |
| `experiments/mechanical_r2_load_math.py` | `af83005a26bd0d3d4258fc3aea7b61142596ca604a2dc1600db242743fefa94e` |

## Scaled tensor review fix held for re-review

The allocated tensor now passes the existing full-dimensionality test after mass-per-volume scaling and before constructing the per-label `MassProperties`. Two synthetic subtests initially failed because the ledger accepted an all-zero scaled tensor and a nonzero tensor rounded to a planar second moment. Both now raise with the label and scenario in the error. The shared load math source is unchanged. Source and test files remain untracked.

| Command | Result | Output SHA-256 |
| --- | --- | --- |
| `python3 -B -m unittest discover -s tests -p 'test_mechanical_r2_mass_ledger.py' -v` | 15 passed | `5dec3db41243f78c81c81720d30e596e997255b86d10ca0f5584fa5ad6cdeb33` |
| `python3 -B -m unittest discover -s tests -p 'test_mechanical_r2_load_math.py' -v` | 24 passed | `42d0437a49a7c174f1f2c63cfdec5ccfd2b47baaf0808ab8af276d5979908f15` |

Output hashes use the same elapsed-time normalization above. Both commands returned zero under Python 3.15.2.

| File | Revised SHA-256 |
| --- | --- |
| `experiments/mechanical_r2_mass_ledger.py` | `34ba94a5b2f7759d6284545dc239abf903bcb14cac809c7d5b957e473aa71af4` |
| `tests/test_mechanical_r2_mass_ledger.py` | `dea84dfd0917672097a5129866f5312f7b6e27a2e8cbc16ecbb5e23e40483518` |
| `experiments/mechanical_r2_load_math.py` | `af83005a26bd0d3d4258fc3aea7b61142596ca604a2dc1600db242743fefa94e` |
