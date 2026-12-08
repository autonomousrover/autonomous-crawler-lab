# Observer wire revision4 feasibility proposal

The full-row sizing template is 43,225 bytes, exceeding the unchanged 40,960-byte NativeShapeState partition by 2,265 bytes. It is a source template, not observed native geometry.

Retain the exact ordered topology stream as five-item row tuples [type, orientation, placement, flags, tolerance-or-null] in a closed tagged object with count and SHA256 of the reconstructed full dictionary-row stream. NativeShapeState becomes schema_version2; enclosing envelopes and all storage budgets stay unchanged. No row, occurrence, placement, flag, tolerance, multiplicity or per-solid readout is removed or rounded. Existing constructor _topology remains unchanged. Reconstruct and validate before proof/equality checks.

The source template round-trip is canonical-byte equal. Encoded complete state: 33397 bytes, SHA256 90f21bf325efe1498a523802340d9d62cc79c1cce0549a538296d7edc306905b. Full before-Perform template and actual capture gates remain mandatory; this does not qualify native or target behavior.

The frozen positive rotation fixture selects13,254 bytes, below the14,430-byte mandatory summary-reference lower bound. Preserve its old source and verified missing-API baseline, add its legitimate too-small-summary refusal within the same method, and form the positive rotation case from a real sufficiently filled active ledger with the unchanged default64KiB cap. Use bounded legitimate prior commits/realrefs and assert actual ledger state before forecasting. Do not fabricate counters or loosen limits. All geometry/proof cases and17method identities remain unchanged.

Alternatives considered: row dictionaries with shared-table references add indirection and cannot guarantee reduction for unique rows; increasing caps or omitting records violates the retained-evidence requirements. Positional tuples give a direct lossless representation. Independent source review is required before adoption.
