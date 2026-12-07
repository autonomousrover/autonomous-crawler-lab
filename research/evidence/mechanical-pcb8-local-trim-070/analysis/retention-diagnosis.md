# Stage 070 terminal retention diagnosis

Run 47936545214 reached the retained parent after all five controls qualified. The expanded attempted manifest records `ValueError: Exact UV wire closure failed`, no qualified edges, and both historical first XYZ and ancestry as unknown. The 447-byte terminal receipt records a second failure, `Manifest overflow`, and binds the preserved attempted manifest. These are distinct failures. An empty qualified-edge list does not establish a verdict for E5 in isolation.

| Measured component | Bytes |
|---|---:|
| Original 345 staged files | 461,065 |
| Attempted manifest gzip | 47,775 |
| Terminal receipt | 447 |
| Total 347 staged files | 509,287 |
| Attempted manifest expanded | 142,170 |
| Terminal reserve | 131,072 |
| Over reserve | 11,098 |
| Serialized `evidence` array value | 76,758 |
| Serialized `files` map value | 56,936 |
| Remaining attempted-manifest keys and values | 8,476 |

The 325 evidence entries each repeat their path, stored length and SHA-256 from the file map. Each also carries distinct expanded length and digest fields. The file map repeats the name in both its key and receipt. The remaining 20 entries are BREPs. Raw preservation is unrelated to the observed overflow threshold: the uncompressed root repeated per-file metadata even though the entire science directory occupied 509,287 bytes.

All 345 original file receipts matched on-disk length and SHA-256. All 325 reports matched the expanded length and SHA-256 in the attempted manifest, totaling 7,818,565 expanded report bytes. All 449 nested file references across the reports agreed with 19 indexed targets. The attempted manifest and terminal receipt are the only files outside the attempted index. The provider-stage ZIP SHA-256 is `c4f7084af459d18c6c00598eafde0542948def633693f461c3d578581a0a1c4a`. The expanded attempted manifest SHA-256 is `d1678614fea32fd90799ed13745e006783b901e75e85562910103c41f2b66d86`.

The attempted manifest retains the full pre-overflow fields and original artifact index. `P-observed.json.gz`, the four E5 measured seed receipts, and both E6 affine receipts remain indexed. The journal ends after `E6.upper-affine.json.gz` without a subsequent E6 classifier or parent outcome. This verifies the retained artifact set and its integrity. It does not establish that observations beyond the stop occurred or that every intended scientific output was generated.

## Prospective terminal contract

Reserve the root manifest for authoritative status, actual failed criterion and reached boundary, eligibility and historical unknowns, essential provenance, aggregate counts, and hashed journal references. Keep one canonical receipt per artifact in a bounded lossless journal shard. Use ordered observation rows to reference those receipt IDs and preserve all expanded size and digest fields. Retain raw data and record order under the existing limits. A completed root must resolve and authenticate the complete index. A journal-write or cap failure must give a bounded explicit failed root identifying the indexing failure and the committed prefix, while retaining existing files and the first scientific error when known. A future implementation should reserve enough bounded metadata space for deterministic finalization before admitting further journal writes.

The existing overflow fixture covers one oversized field. A future suite should model hundreds of small files and large aggregate metadata, verify all root-to-journal and journal-to-artifact references, and compare complete reconstructed fields and order. It should also inject journal failure, a missing or inconsistent reference, and exact-cap boundary conditions. These checks belong to separately authorized prospective work. No inputs, run records, budgets or source changed in this diagnosis.
