# PV071 observer test and scope V2 review

**Spec PASS. Quality PASS for the guarded test-only baseline.** The test parses to 6 pure and 11 native methods. Its exact source digest and size match the 65,330-byte scope's recipe pin. The scope delta is limited to that pin, G10's new policy, QEMPTY's role, and two associated operand subrecord hashes. Existing helper and frozen ten-method suite digests are unchanged.

G10 now explicitly requires qualification-only directed comparisons even with nonsuspect readback. The fixture independently sees one COMMON and two CUT owners, establishes main COMMIT before the children, and checks one counted summary. The source-supported Operation enum readback uses the owning BOP. No extra operation slots, target credit or suspect flag are introduced.

QEMPTY now reaches exactly one real owning FUSE after QSEP qualifies. The spy retains the owner without altering it, reads the owner diagnostics independently, and compares both full streams byte-for-byte against retained evidence. It requires the exact EmptyShape warning and rejects an unexpected clean exit. Available result evidence or explicit native null/unavailable reasons are required, and storage COMMIT does not grant geometric eligibility. OCCT source predicts the warning; the exact runtime outcome is pending.

The scope stays within 64 KiB and 17 missing-API failures remain the prospective baseline. No tests, imports, jobs, downloads, network, reservation or scratch were used. Proceed with test-only publication and retain actual guarded RED before production observer work.
