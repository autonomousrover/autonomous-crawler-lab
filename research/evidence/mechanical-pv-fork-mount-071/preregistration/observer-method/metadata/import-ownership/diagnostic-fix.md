# PV071 import guard — diagnostic-only correction

Frozen helper:240,916 bytes, SHA256 `99812fc7eaa1f5db3f4911699a8aae0e86531eb8d6c65c2c6bc986a008fbb067`.

Changed exactly one message word in `_obs_native_import_spec071`: ` spec location/loader changed: ` becomes ` spec origin/loader changed: `. The existing false `has_location` rejection still raises ValueError at the same branch. No predicate, source/ownership/export check, geometry, tolerance, API, import, profile or test assertion changed. For label `fixed` the message now contains the frozen `origin` discriminator.

Root reported actual ordinary run48071723181/job147496024986: the valid separate-wrapper positive passed, while the sole `wrong-fixed-extension-origin` subtest failed because its correctly raised ValueError said `location` and the frozen regex required `origin`. This worker did not independently audit that run/provider/tree; root owns that verification. Later audits/build were unreached. The correction is source-only and is not a passing-test or native-runtime claim.

Created `.tools/pv071-import-guard-diagnostic-before/` exclusively before editing, retaining the exact240,918-byte helper SHA256 `4f2c5a042fcafbb1b0ae28f0c5738274dd37d8db900e5207f0b0956f828d2c04` and the existing implementation reports. Snapshot index SHA256 `332398e10645ff53d61fcdb4266f30ed12714a0a4cb6ab00afafab07e85d523f`; copy readbacks matched. Replacing the one new message fragment with the old fragment restores every original helper byte and hash. Qualified42,423-byte prefix remains SHA256 `4570acdddfa4d016c15c9ac61cb06c08d583a5986db63185ee3fcfff0236f9b8`.

AST parsing, exact one-occurrence replacement, exact inverse and prefix checks passed. No tests, subject/native imports, network, installs, jobs, publication or delegation occurred. Other authentication sources were not edited. Root owns all subsequent digest/profile rebinds and actual hosted verification. All native/observer/target/hardware/vehicle/C00 credits remain false.
