# Stage 070 collector implementation

`experiments/mechanical_r2_pcb8_local_trim_070.py` SHA-256 `3adf103a1f54e8e3237f7f1444cc24d81c58d77cd058d5128a3b4227b2a8c739` implements the v3 proof and collector. Python 3.11 AST parsing succeeded. Hosted run 47920885288 demonstrated the missing-module RED. The frozen 33 new tests still await hosted execution against this source.

- Exact rational UV winding, closure, shared seam and open-strip checks use native binary64 inputs. The separate 3D checks retain signed residuals and v2 exactness diagnostics, and apply the registered minimum tolerance to each directed comparison.
- The source gate verifies 17 historical files and four current additions, the 069 provider archives and the authenticated readback and census. The runtime gate checks the 58 pinned packages and thread settings. Native modules load lazily from verified absolute source bytes, first the frozen 069 primitives and then helper 070.
- Six cases request the fixed 24 classifier observations. Evidence storage retains raw reports and deduplicated BREP bytes under fixed caps. Failure manifests preserve available partial evidence. Historical first XYZ and ancestry remain unknown, and final engineering eligibility remains false.
- Future hosted preflight uses `python -B experiments/mechanical_r2_pcb8_local_trim_070.py --verify-inputs-only --source-commit COMMIT --pinset-sha256 SHA256`. Collector execution substitutes `--out DIR` for `--verify-inputs-only`. These entry points require the approved pinset and source parent binding. Actual hosted execution, native bindings and output sizes await verification.

Independent review and guarded hosted software verification are the next checkpoints. This assignment launched no tests or native work.
