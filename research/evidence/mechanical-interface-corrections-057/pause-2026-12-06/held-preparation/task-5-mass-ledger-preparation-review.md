# Task 5 synthetic mass ledger preparation review

Reviewed the two untracked ledger files in the lab worktree against the preparation brief and owner report. Their SHA-256 hashes and the load-math dependency hash match the owner report. This review used invented native properties and budgets only.

## Spec verdict — Changes requested

- **Important. Degenerate native solids produce a closed ledger.** At `experiments/mechanical_r2_mass_ledger.py:124`, a positive-volume record passes the generic aggregate validator even with zero inertia or with the line tensor `diag(0, 1, 1)`. Both violate the positive-volume native solid contract. With a 2 mm³ volume and an 8 g budget, the zero input returned a closed 8 g aggregate with zero central inertia. Keep the generic validator and add a native-solid-specific full-dimensional check, with explicit numerical handling and fixtures for degenerate native volume tensors.
- **Important. Positive shares can silently overrun the row budget.** At `experiments/mechanical_r2_mass_ledger.py:267`, allocation rounding is unchecked against the supplied budget. A three-subnormal-ulp row total with two equal shares produced two positive allocations of two ulps each and closed at four ulps, one third above the budget. In each row-total scenario, reconcile computed per-label masses against the original budget under the declared tolerance. Fail closed if the requested split is numerically unrepresentable.

## Quality verdict — Changes requested

- **Important. Unknown classification records take the installed-mass branch.** At `experiments/mechanical_r2_mass_ledger.py:216`, every object except an `Exclusion` follows the allocation path after attribute reads. A synthetic record with valid label/owner/share and an additional `disposition="raw_stock"` silently contributed all 8 g. A mapping record raised `AttributeError` instead of the advertised `ValueError`. Validate the classification type before reading fields, and reject values outside the explicit `Allocation`/`Exclusion` contract.

## Independent controls and scope

A hand-derived three-solid control covered a two-level alias chain, shares within tolerance that required normalization, and an offset donor. Payload, donor and whole masses were 8, 2 and 10 g. The whole cross term was 5 g mm² and the first grouped diagonal matched the direct aggregate to floating-point tolerance. The three findings above were reproduced in a separate in-memory Python probe with a zero exit status. The owner's 11 ledger and 24 math tests are recorded in the handoff.

No Critical or Minor findings. Actual Task 5 configuration, input compatibility, and execution remain later gates.


## Re-review — Spec changes requested, Quality pass

Verified the revised ledger and test hashes against the owner report. The reviewed load-math dependency hash is unchanged.

- **Closed.** Native validation rejects the original zero and line tensors, plus both axis-aligned and oblique planar controls. Diagonal controls on either side of the relative `1e-12` spatial second-moment floor produced the expected decisions at scales `1e-200`, `1`, and `1e200`.
- **Closed.** The equal split of a three-ulp row budget now raises `ValueError`. A four-ulp budget split equally closes at four ulps.
- **Closed.** A mapping and a record with raw-stock disposition and allocation fields both raise the classification `ValueError` before any field access.
- **Important. Mass scaling can erase valid native inertia.** At `experiments/mechanical_r2_mass_ledger.py:300`, a finite and positive scale factor can still underflow the actual tensor entries. A synthetic volume of `1e-120` mm³, native diagonal `(1e-200, 1e-200, 1e-200)` mm⁵, and budget of `1e-300` g closed at the supplied mass with an all-zero central tensor. Check the scaled tensor for resolved full dimensionality before constructing a solid's mass properties and fail closed where a scaled tensor is unrepresentable.

No other Critical, Important or Minor findings. Independent probes exercised the numerical boundaries using synthetic data. Project compatibility and execution remain later gates.


## Final synthetic re-review

**Spec: Pass. Quality: Pass.** The scaled-tensor finding is closed. The ledger now checks full dimensionality after allocating mass and before constructing per-label mass properties. An independent probe rejected complete underflow, rounding to a planar tensor, and overflow. Two positive controls retained their expected central inertia at `1e-300` g mm² and at the smallest positive float. The 15 ledger tests passed in an independent rerun.

The final ledger and test hashes match the handoff, and the load-math dependency hash is unchanged. No Critical, Important or Minor findings remain for the synthetic preparation. Actual Task 5 configuration, compatibility and execution remain later gates.
