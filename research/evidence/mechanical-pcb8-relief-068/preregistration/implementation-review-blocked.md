# PCB8 stage 068 implementation review

**Blocked on failure diagnostics and the exact terminal evidence cap.**

1. The final material adapter already rejects unstable and invalid observations. `capture_state` calls `_pair_ok(states)`, which checks the real operand and owner stability, validity, native occurrence, closed single Solid and finite properties. The earlier concern about a qualification bypass does not apply to these final bytes. The verified defect is narrower. The main bridge passes `retain_brep` but omits `retain_report`. In that path, rejected sampled flags, properties and poses are lost even though BREP files survive. Pass both callbacks in an active context. A minimal pure regression can call the actual bridge with an active fixture and a patched material adapter that writes invalid sampled state through the report callback before raising. Verify denial and exact retained report identity.
2. The final manifest is written without checking the fixed manifest reserve or aggregate science limit. Many individually admitted small state and BREP files could make the manifest exceed its reserved bytes. Enforce the final serialized cap and provide a bounded failure receipt if the full index cannot fit, preserving already written evidence. A capped failure receipt cannot qualify the case.

The reviewed geometry path uses only the two independent tray/screw arms, the six directed full-band comparisons with vertical and transition checks, the thirteen probes and actual screw witness, and complete directed tray loss and outside-envelope tests. No external seats or structural claims are added. The retained OCCT source confirms that a contained vertex produces zero with InnerSolution true and coinciding reported solution points. The actual pinned OCP Python overloads and its three fresh control outcomes still require native evidence. The nominal path retains a separate valid empty Common and original null meaning. The adverse path uses the historical bounded positive checker. Archive and executing source receipts remain independent.

BREP and state evidence is deduplicated by digest with bytes rechecked on reuse. The case and aggregate gzip caps act during serialization. The hard runner timeout must still be wired during route integration. Mid-operation termination can leave retained BREP/state files without their enclosing operation report. That is an explicit partial-only limitation of an external hard kill and does not independently block the chosen scope. If ordered completed-operation trace is desired, persist one create-only compact operation receipt only after all after-state checks. Include sequence, operation name, outcome and native state/BREP references under the existing cap. A pure regression should write one such receipt, fail a second operation before prior receipt replacement, and verify the first receipt and raw references remain exact. Never synthesize the interrupted operation's completion.

No source edits, tests, native work or artifact transfer occurred during review. The route, actual pinset and one-shot controller remain absent.

## Reviewed SHA-256 values

- `experiments/mechanical_r2_pcb8_relief_probe.py` — `1079aadc5ccf7d07245f8344e5ce3857fb3f6f44d7514aab946d7020b8468b70`
- `experiments/mechanical_r2_pcb8_relief_material.py` — `06d63bfb0552a9973fc6be4c29d97b5665634e3e68ee64f76ca89390c387f43f`
- `tests/test_mechanical_r2_pcb8_relief_probe.py` — `1b2a88d7c6035c602ba18fca6f10aee6f2d4f4660d71e53f8477a3169851997b`
- `research/evidence/mechanical-pcb8-relief-068/preregistration/scope.json` — `6d75f9b5b70525c813dda3d42028df257212c2a0a24a8b4d98e71360681baf1c`
- `research/evidence/mechanical-pcb8-relief-068/preregistration/pcb8-protected-witness-contract.json` — `570c4e928b7a68466198a6d64cc0ae0b7673f4328407a02fe94f91ecca25c293`
