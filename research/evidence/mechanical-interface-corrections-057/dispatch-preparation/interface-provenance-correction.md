# 057 component probe provenance follow-up

The fix addresses the two method findings in the independent review of the 057 preparation. It is bounded local preparation against checkout `504054daad65451eb0f0a5e6329e05de4c7d6514`. No dispatcher reservation was needed for the pure Python and read-only Git checks. All native work remains on the pinned GitHub-hosted backend after fresh review.

- Assembly STEP replay runs independently of source reconstruction. It retains every named owner hit, its solid occurrence paths and properties, strict edges and residuals where a child reference exists, and the resolution for each recorded index. Exact/sanitized name collisions and repeated matching children stay ambiguous. A source-independent replay requires a unique named single solid, historical index zero, and a strict match to the pinned historical native instance properties. An indexed multi-solid harness retains inventory with a null selection when source child properties are unavailable. Replay variants and each applicable swap preserve errors in the corresponding result without discarding the selected evidence.
- One thread-local profiler captures only the pinned `solar_revision.panel_body` return frame and restores the previous profiling state in a finally block. The captured objects are the actual supplier import and the input, oriented and moved populations used in that call. Cumulative occurrence links independently require unique native `IsEqual` identity. The producer's actual `flatten` rows are checked against the traced posed junction, so a duplicate or a changed traversal position cannot silently make row 26 the junction. The packet has an aggregate native panel row but no historical per-child reference. That historical identity stays null even when the reproduction proves its own row 26. Direct occurrence graphs preserve multiplicity separately from the producer's enumerated matcher rows.
- Existing raw controls, strict property gates, pair ordering, pinned source geometry, witness thresholds and eligibility metadata still apply. Assembly and roof replay retain the packet gzip payloads and remove temporary expanded files. Fresh panel coupons use owned scratch and keep `posed-panel.step.gz` and, when the junction trace resolves, `posed-junction.step.gz` as flat create-only artifacts, with compressed and uncompressed SHA-256. Coupon import failures still retain any exported gzip artifact. No test scratch remains.

## Exchange property errors

The reviewed checkout already handled an error-only property record with `p.get("valid")`. Two pure tests now verify that the original structured property errors survive the replay. A source property failure can use a verified packet singleton for the exchange-only query, with a null hybrid query for the failed source operand. An imported candidate property failure retains the other observed candidate and the other operand's selection. It leaves the affected operand and the query unresolved because the full candidate population could not be evaluated.

Panel tables now keep failed property measurements on their own occurrence rows. The source dossier also retains errors at the individual source, oriented and posed measurements and in the aggregate reference. An occurrence with unavailable properties remains unmatched while the other rows can still form strict edges. The regression verifies the failed row and both adjacent valid rows survive and the residual and measurement stay null where undefined.

## Local verification

```sh
python3.11 -B -m unittest discover -s tests -p test_mechanical_r2_interface_probe.py
GIT_NO_LAZY_FETCH=1 python3.11 -B -m experiments.mechanical_r2_interface_probe \
  --git /Library/Developer/CommandLineTools/usr/bin/git --verify-inputs-only
```

The installed Python 3.11 ran 19 pure tests successfully. The first red test runs identified the missing replay and capture entry points and then the missing exact matcher-row result. Both files compiled in memory. The input-only command verified 30 exact payloads, including the native instance properties. CLT Git showed no experiment or supplier STEP path changes between producer and packet commits.

| Payload | SHA-256 |
| --- | --- |
| Probe | `2ac8e18d0df86702fc703107d36e0a1b9d240ebfbe091f0b1478e90d2d32f3e3` |
| Pure tests | `669d5bafa799cf9a8646382b20b513ed6f9265e7ecabab85ae2abb70ffdb3471` |
| Historical native instance properties | `d0bcf0543f92a4d415f8960fc6a01fef0f9e0a1a791f815ae230b0f693ccb402` |

After fresh review, run in the pinned Linux workflow with both immutable refs already available and upload the full flat output on success or failure.

```sh
GIT_NO_LAZY_FETCH=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python -B -m experiments.mechanical_r2_interface_probe \
  --output "$RUNNER_TEMP/057-interface-probe"
```
