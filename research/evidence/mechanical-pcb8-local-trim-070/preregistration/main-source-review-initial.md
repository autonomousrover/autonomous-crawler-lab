# PCB8 local trim 070 main collector source review

**Spec HOLD. Quality HOLD for the reviewed main source.**

1. Production archive preflight cannot accept the retained provider summary. The exact ZIP contains `result-index.json` at its root, and line 840 passes that name to the reader. Line 756 requires a slash in every member name. Permit a safe canonical root member while continuing to enforce the fixed accepted member, unique entry, length, digest and CRC.
2. At lines 1025–1029 the collector accepts the returned owner/trim bundle without itself persisting or reconciling it to a durable full-bundle receipt before source validation and geometric judgement. Incremental helper emissions preserve partial progress. They do not guarantee retention of the exact returned evidence. Store or reconcile the authoritative raw bundle before interpreting it.
3. At lines 460–483 the collector can lose a sampled invalid starting state before any emission. It can also lose a returned raw classifier observation if either independent subsequent snapshot raises. Retain the observations already available and record a bounded partial failure before rejecting either path.

The static review otherwise found the exact UV ring, seam and clipping logic, packed seed, literal classifier flags and pairwise rational 3D bounds consistent with the v3 contract. The source closure fixes the 17 retained files and four added protocol/source paths. The loader executes the hash-checked bytes by absolute path. Future native helper integration must substantiate live adaptor association, query identity, source namespace and raw receipts. Input pinset, route and native execution remain pending.

Python 3.11 AST parsing passed. The 33 frozen tests have only reached the missing-module gate to date. No module import, tests or native work ran in this review. No changes to 069 or original acceptance gates.

| Reviewed source | SHA-256 |
| --- | --- |
| main | `3adf103a1f54e8e3237f7f1444cc24d81c58d77cd058d5128a3b4227b2a8c739` |
| tests | `3aec94413d73ca750930e168b26d1aed5b7fb88e0b52b0c157823c648c2c3396` |
| scope | `274939c4a4f21d539bc1535f836643e99a3146de5bcb83ae156c51eb28deb4fa` |
| protocol | `6b3d14f08cb35c31948ddadfce1f9c3b04c2cbbf7edca6131d91804209b1cc40` |
