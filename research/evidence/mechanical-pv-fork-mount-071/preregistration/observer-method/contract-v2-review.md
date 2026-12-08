# PV071 observer contract V2 re-review

**Spec PASS. Quality PASS for schema and test-freeze planning.**

- Typed proofs now bind the ordered operand states and registration lineage, exact frame/phase/direction/mode/role, and owning operation and committed receipt. Native separation and containment seed expectations and valid-but-misbound proof negatives exercise the intended distinction.
- The fixed box profile uses the existing audit, limits and committed receipt APIs. Component caps sum to 976 KiB expanded and 1,880 KiB compressed per operation, with a separate checked forecast for temporary/rotation/ledger/index overhead and terminal reserve. The nonzero insufficient-headroom test specifically denies Perform before the smaller BEGIN completion hold could be mistaken for capacity.
- Qualification is authenticated and isolated in the storage-only C03 bucket with target credit false. The target factory still requires the full real-source scope and does not borrow box certificates.

Freeze exact fixture source/binding scope and pure/gated test contract. Observe the guarded test-only baseline before implementation. Actual observer behavior, target retention capacity and C00–C09 remain unqualified.

Source-only review. No native imports, tests, jobs, network, reservation or scratch.
