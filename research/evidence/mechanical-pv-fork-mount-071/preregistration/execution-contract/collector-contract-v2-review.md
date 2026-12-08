# PV 071 collector contract v2 review

**Spec PASS. Quality PASS for pure schema and test freeze.** The prior two blockers are resolved.

One logical detail slot now covers a multi-row active ledger, including before its first completed operation. Sealing preserves the slot and exact framed bytes. BEGIN/RESULT stay together under the 64 KiB expanded cap. Frozen Journal summaries and external detail artifacts compete with ledgers for the same eight per-case and 48 global slots. Preflight charges all raw, gzip, pending, index and current-receipt overlap. The 128 KiB reserve remains inside the 8 MiB total and separate from success traffic.

The durability and recovery ordering is testable. Fsync of the input and BEGIN/current RUNNING precedes the operation. Fsync of RESULT/current COMMITTED precedes verdict. Torn, valid-but-unadvertised and ambiguous-generation tails remain byte-preserved without becoming verdicts. Raw removal follows verified lossless gzip and durable index/current promotion. No rotation admits extra logical rows by erasing a prior slot.

The committed scope keeps actual execution commit/tree, own digest and live handles in the independently authenticated external receipt. The two hosted raw inputs total 23,078,511 bytes. The existing positive-only constructors remain distinct from the future valid-empty observer. Software CI 47964937575 reported four pure passes and six native skips. This review establishes neither retention feasibility nor native qualification, and ran no code or jobs.

- Markdown `3b35d769215e14e9d099bdcb2fe267e255c7dd3a67e82b22e2e89d287d8a5b8b`
- JSON `69c5148d89792519abc5f632a0f4ed84e9fcd9e97ba7e1e977ef8124dbc2f381`
