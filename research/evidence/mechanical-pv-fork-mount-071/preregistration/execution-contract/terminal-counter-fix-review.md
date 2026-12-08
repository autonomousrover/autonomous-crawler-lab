# PV 071 terminal-counter fix review

**Spec PASS. Quality PASS for guarded ordinary software revalidation.**

Hosted run 47976119685 exposed a TypeError in EvidenceStore._verify. The inventory unpack assigned its terminal byte count to the same variable that held the parsed terminal JSON, then the completed-state check indexed that integer. The correction changes exactly three occurrences to terminal_bytes, at unpack, the reserve check and the returned byte counter. Parsed terminal checks and the fail-closed completion conditions are preserved. Reversing those three replacements reproduces the exact c568 source digest.

The original pure-helper prefix and frozen tests match. Python 3.11 AST parsing passed. Both hosted admissions were ready and software validation exited 1 with 144 prior/current passes, eight skips, zero failed assertions and 18 error records across 16 methods. Later audits and build did not run. This review did not execute tests or native code. Actual hosted revalidation is pending.

- Source `ccfa3a7796bd5f77f85ea8661f41bfb4fa19a91163e399b344ed30d359924022`
