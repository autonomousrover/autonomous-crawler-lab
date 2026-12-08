# PV071 import ownership design review

**Spec PASS. Quality PASS for regression authoring only.**

The finite set of 318 public wrappers matches the first-level wheel inventory plus the root. Independently regenerated all expected source recipes, verified their lengths and wheel CRCs, and reproduced the 39,253-byte FilePin manifest digest. This does not authenticate unacquired wrapper bodies. Actual installed-record identity, uniqueness and exact source bytes remain required. All pinned input and evidence hashes and the untouched 42,423-byte qualified helper prefix matched.

The proposal preserves the exact canonical-object branch. For a separate public wrapper it requires the exact known source, private origin and unique versioned installed owner, then exact identity for exported bindings. The root extension attachment and the independently checked immediate child wrapper are treated as narrowly defined module graph edges. The 14 nested two-dot wrappers remain ineligible for the wrapper branch because their standard relative target differs from the canonical module.

The first regression exercises the original guard through a credible synthetic graph and treats rejection of the valid separate wrapper as the predicted explicit assertion failure. The existing ten identities, original assertions and independent negative cases remain required. The test/profile/reader/controller pin order admits a test-only source checkpoint before changing the helper, with no hash cycle or budget change. No actual RED, native run or target qualification is established by this review.
