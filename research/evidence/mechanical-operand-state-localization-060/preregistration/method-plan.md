# 060 operand-state localization contract

## Prior evidence and scope

Controls059 attempt01 ended with exit 1, not a resource stop. Both disjoint operand inspection reports differ only at the serialized fingerprint. Those reports do not include raw serializer bytes or the independent flags from the complete state equality check. In the current code, `support.state` calls build123d's `serialize_shape(shape.wrapped)` and hashes the exact returned bytes, then separately traverses `band_flags`. The flag traversal includes OCCT topology flags, child Free, and hex-encoded underlying vertex/edge/face tolerances. `inspect_shape` reports the state hash only. Thus repeated inspection is itself a serialization operation. The existing immutability gate and null disjoint volume stay unchanged.

060 is an analytic-only attribution diagnostic. Use identical fresh disjoint boxes and the existing 0.01 mm gap. No STEP, assembly, supplier, historical producer reconstruction, acceptance changes, warm-up fix or automatic next stage. Register a new stable planned node before hosted execution. Preserve 059 and its exact receipts.

## Compare independent units with paired endpoint snapshots

Each unit uses one newly constructed disjoint pair. Record the before and after snapshots of that same pair. Compare only samples within each unit for operand mutation. Apply the operation prefix between snapshots. Sample independent flags, save exact BREP bytes, sample flags again, then retain semantic inspection and its timestamp. For raw Common retain exact result bytes after both operand snapshots. Keep available files and the unit error when an observation fails. Record the actual unit order and snapshot timings. A process-global first-call effect remains a limitation of this single-process design.

| Unit | Endpoint operation prefix |
| --- | --- |
| serialization-only | Serialize each operand once before recording the endpoint snapshot. |
| inspection-only | Inspect each operand once before recording the endpoint snapshot. |
| solids-lookup | Inspect operands, serialize them, then call each operand's solids lookup. |
| raw-common-build | Repeat the solids prefix and run the same non-destructive single-threaded raw Common as 059. |
| result-inspect | Repeat the build prefix and inspect the Common result. |
| result-measure | Repeat the result inspection prefix and perform the same result measurements as 059. Use the existing Compound cast, record the raw shape dimension and result type, call the result's solids lookup, and read volume only when solids exist. |
| operand-postinspect | Repeat the result measurement prefix, serialize operands and inspect them again. |
| geometry-change | Deliberately translate the right operand on a fresh pair to prove the detector flags a known geometry change. |

The shams identify observer sensitivity. Comparing flags immediately around serialization distinguishes a state change inside the observation from a difference already present at the endpoint. If the serialization sham is sensitive, preserve both exact samples and report no attributable first operation. An inspection-only divergence is a diagnostic finding about the observer path, never proof of benign caching. A detected change retains ineligibility, even if evidence collection itself completed. If the deliberate geometry change is missed, fail the diagnostic.

## Proposed code and report boundary

The expected entry is `python -B -m experiments.mechanical_r2_operand_state_probe --output NEW_DIRECTORY`. Reuse the guarded 059 runtime verification and CAD lock before geometry. The pure tests patch small internal native seams: `fresh_pair()`, `serialize_operand(shape)`, `operand_flags(shape)`, `inspect_operand(shape)`, `raw_common(first, second)`, and `move_operand(shape)`. Implement each using the existing native operations and return their actual values.

Write create-only `<unit>.json` reports with a boundary name, UTC start and finish, diagnostic scope, classification, `baseline` and `endpoint` samples, and raw Common artifact metadata where produced. The result measurement and subsequent unit record `result_measurement` with `raw_dimension`, `raw_result_type`, `solid_count` and `volume_mm3`. The empty-result measurement of 0 does not authorize an accepted Common volume when the operand state changed. Each operand sample keeps its exact serialization artifact metadata, flags before and after serialization, and semantic inspection. Artifact metadata carries a relative path, byte count and SHA-256. Persist bytes before subsequent potentially failing observations. A unit with a captured failure keeps its sampled evidence and error. The terminal manifest records runtime, threads, source/lock/code hashes, output hashes, timing, classification and eligibility false. `diagnostic-completed` means all evidence was acquired, not that a changed operand passed. Record earliest differing ordinary boundary only when observer checks support attribution, and never include the deliberate positive detector as a natural difference.

Guarded RED target: `python -B -m unittest discover -s tests -p test_mechanical_r2_operand_state_probe.py -v`. Expected current failure is a missing successor import. Native regression remains hosted and must use a separately reviewed and registered request.
