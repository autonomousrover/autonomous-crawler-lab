# Private runtime loader fix

The first metadata characterization failed before the CAD reader started. Its private Python 3.11.15 installation and all 58 locked package versions were verified. Both shared resource admissions passed; the measured capture baseline was 66,584 bytes. The private capture interpreter exited 127 because its loader could not locate libpython3.11.so.1.0. No metadata geometry or fit results were produced. The [failure receipt](../../../../metadata-first-native/7906dd4d935f1eef8a954635202985eb3534264e/run-48051590717-attempt-1/root-verified-failure.json) and original provider archives are preserved; the failed execution remains permanently observe-only.

The [reviewed fix](source-review.md) forwards the pinned installer's library environment from the validated private runtime into capture and terminal probes. The regression checks that handoff while preserving all ten method identities and prior assertions. The reader changes only its profile authentication hash. No geometry, numerical gate or resource budget changes.

The [previous ordinary run](previous-ordinary.json) passed 176 of 195 combined methods, with 19 explicit native skips, zero failures/errors and seven wrapper passes; it built 109 stage pages. Those results apply to source 01f9affce60c405e8e4a7a758214c654a35744ad. The current fix has received static review only. Its guarded hosted ordinary test/build is pending.

A successful software run will permit a separate fresh immutable native launch review. Metadata completion, the full observer qualification, real-source fit checks, manufacturing review, loaded-platform verification and final publication remain open. Synthetic checks carry no engineering credit.
