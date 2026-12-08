# Capture 065 attempt 01 failure analysis

Run 47823621890 stopped during workflow-history verification, before the inputs phase or any resource reservation. The retained result index lists no stage output. The attempt produced no screenshot, Chromium execution or native execution.

The controller receipt shows two precreation ref and history checks and a successful ref observation at 12:46:56.253251 UTC. The runner's first history receipt at 12:47:03.913843 UTC records one hashed page, no observed run IDs and the missing-current-run reason. The parser reaches that reason for this evidence only after accepting a complete zero-count page. The gate correctly denied execution because it could not establish the exact first push. The integration owner's later read showed the same run and marker. That shows a visibility change between observations. It does not identify the provider's underlying reason.

For a new reviewed attempt, a short read-only poll may repeat only after a structurally valid and fully read empty snapshot. A nonempty snapshot missing the expected current run gives no safe reason to continue. Each poll should start at page one and retain its timestamp, page hashes, counts, IDs and decision. Use a deadline and finite attempts. Deny immediately for a prior run, wrong SHA, duplicate or changing pagination, malformed response, HTTP failure or timeout. Require the same exact-current-run and earliest-ID checks before checking capacity. Keep the reviewed capture budgets and shared state.

Any new capture needs an independent attempt02 ref from a newly reviewed source. Attempt01 stays immutable. This analysis used the retained controller receipt, workflow history, provider summary and source parser. No network requests, captures or jobs were started.
