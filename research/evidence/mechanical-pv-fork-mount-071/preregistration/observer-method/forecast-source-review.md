# PV071 forecast selected-cap correction

**Spec PASS. Quality PASS for source integration.** The diff from the frozen HOLD source contains only the selected-cap fixes and the required argument threading. Existing compressed and expanded refs use selected gzip_bytes and case_expanded_bytes. Existing shard lengths use selected detail_expanded_bytes. Those invalid inventory combinations raise ValueError during audit validation.

The rendered group summary is checked against min(65,536, selected detail_expanded_bytes), while its physical/expanded forecast keeps the existing conservative allowance. A valid prior audit with insufficient summary capacity returns the closed refusal result with SUMMARY_TEMPLATE_LIMIT. The prior 13,254-byte fixture is consequently a refusal case, as required. The separately revised positive fixture should preserve the normal cap and prove rotation with a genuinely filled ledger. No deduction for future deduplication or other budget changes appear in this diff.

Source-only review. No tests, imports, native work, network or jobs. Actual guarded execution and template feasibility remain pending.
