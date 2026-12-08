# PV 071 evidence implementation review

**Spec HOLD. Quality HOLD.** Two fail-closed gaps remain in the frozen candidate.

1. At lines 976–983, commit_operation accepts an empty reference list. It emits a RESULT and require_committed subsequently grants storage credit although no result or failure diagnostic exists. Reject empty result references before writes and apply the same rule to authenticated RESULT frames on recovery. Empty optional links can remain valid.
2. At lines 1306–1314, finish computes false storage validity but still honors requested completed status. For a concrete case, create a store with no active shard, add an unindexed regular file and request completed. Recovery reports a valid prefix with unresolved extras, and finish writes completed with storage_valid=false. Require valid recovered storage before finalizing completed. Recovery should reject a completed terminal whose storage_valid is false.

The original module prefix hash matches. The appended compiler re-authenticates the source and derives the complete expected 59/19/6/64 plan instead of trusting an unkeyed plan digest. The ledger checks digital frame incidence, deduplication and physical promotion overlap. The identified gaps are storage validity issues, independent of later native input/owner/result semantics and capacity.

Source SHA-256 `4dceb26d2b85c08bb0c2b6e2fa255895a86d61028de47b08a66f1933b82bcdcc`. No test, production import, job or native operation ran in this review.
