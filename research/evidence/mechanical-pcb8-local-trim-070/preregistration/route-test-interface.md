# Stage 070 native route test contract

The five new pure dispatcher tests append `native-pcb8-local-trim070-attempt01` at index 19. They check the first-push request, authenticated history, Ubuntu 24.04 and the byte-identical native policy, then exercise mocked routing through all three guarded phases.

- `hydrate_pcb8_local_trim070(head, parent, summary)` hydrates the exact HEAD closure and pinset. It invokes the collector with `--verify-inputs-only --pinset-sha256 SHA256 --source-commit PARENT`. The exact stdout receipt is retained before enforcement of the 21 current hashes, 17 historical hashes, one raw member, 069 lineage, protocol and scope, and false final eligibility.
- `run_pcb8_local_trim_native(tools, summary, output, parent)` uses the verified Python 3.11.15 environment and existing pinned native install contract. It passes `--out DIR --pinset-sha256 SHA256 --source-commit PARENT`, bounds the worker to 240 seconds, and preserves staged partial evidence.
- The tests use mocked guarded dispatch calls. Actual resource admission, native execution, and evidence caps remain implementation and later hosted verification responsibilities.

Base test SHA-256 `0fc42930008b1e0c56442ef009fb3931ac6eca79c77314bf782b9b8affede7e0`. New test SHA-256 `1b607899e0ae2c789b40f7696f7e4c01527967f060c5754b3b808cb85559ef9e`. Python 3.11 syntax parsed. Hosted missing-route RED is pending.

The receipt tests deny three valid-shaped but wrong 069 lineage values independently: run, marker, and source.
