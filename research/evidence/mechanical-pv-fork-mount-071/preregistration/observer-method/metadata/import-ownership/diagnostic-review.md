# PV071 import guard diagnostic correction review

**Spec PASS. Quality PASS for authentication rebinding and guarded ordinary verification.**

Run 48071723181, job 147496024986, failed at the sole `wrong-fixed-extension-origin` subtest. The valid separate-wrapper control was reached and accepted. The altered extension spec correctly raised ValueError, but the diagnostic said `location/loader` while the frozen subtest required `origin`. The combined suite recorded 175 passes, 19 skips, one failure and zero errors, and all seven wrappers passed. Both shared admissions were ready, with no recorded resource stop. Downstream audits and the build were unreached.

The original 16,945-byte archive passed CRC, mirror and summary hash verification. Saved provider records bind the failed run and tested tree, and source pins were checked against immutable tree bytes.

The revised helper replaces only `spec location/loader changed` with `spec origin/loader changed`. The same predicate raises the same ValueError category. The exact inverse restores the previously reviewed helper, the qualified 42,423-byte prefix is unchanged, and the frozen test has not changed. Ordinary verification of the revised source and independent native qualification remain pending.
