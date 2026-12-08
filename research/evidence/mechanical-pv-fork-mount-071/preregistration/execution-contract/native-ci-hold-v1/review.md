# PV 071 native CI runner source review

**Spec HOLD. Quality HOLD for the release candidate.** The mock-based ordinary software baseline may exercise its intended contracts, but the real supervisor can falsely credit a late completion.

At tools/pv071_native_ci.py:533–535 the timeout flag requires a child still observed alive. A child that exits just over the 240-second boundary can already be reaped by the loop condition or its post-deadline poll, leaving timed_out false. Lines 598–609 then accept a zero return and a passing internal report. The internal suite timer starts after its source, closure and runtime checks and can be below 240 seconds even when supervised wall time exceeded it. Require affirmative supervisor-observed completion by the monotonic deadline before crediting success. Preserve late status, actual reaping outcome and available raw output. A focused injected late-success boundary case would verify this without native work.

The production CLI otherwise takes Git context from the actual checkout and separately checks first-created push fields, producer bytes and exact branch-only workflow. It runs install/tests through the unchanged default-shared guard, authenticates checkpoint path/workspace/command/policy, rechecks pinned runtime/library and validates all ten exact test IDs without skips. The terminal preserves the limit on target and collector eligibility. This was static source review only.

- Runner `c1af1d7211d38e9ae0e8e41452c2ca25aa78b24485337219d2d193845ca63eb6`
- Workflow `c57c7ee82b289527366b267385b55d695ba92d067618239a9faf465e049fb317`
