---
name: evidence-audit
description: Use when reviewing research reproducibility, checking historical tool versions and component manuals, or assessing whether notebook and graph claims are supported before publication.
---

# Audit research evidence

Resolve `PLUGIN_ROOT` as two levels above this skill folder. Read its
`references/research-contract.md`. Start with the requested records and their
source snapshots; identify scope and coverage explicitly.

Run `validate`, then examine actual notebook content and linked manifests.
Confirm exact tool versions match the producing run, source SHAs identify the
intended snapshots, and input/result hashes match. Verify that reproduction
commands, units, seeds, failures, exclusions, limitations and next steps are
substantive. Check component identifiers, revision compatibility, manufacturer
manual URLs and live external links using primary sources.

Treat headings and metadata presence as structural checks only. A simulation
can support a modeled conclusion, not measured performance; a replay does not
rerun physics. Preserve unresolved gaps as gaps. Report stale manifests, missing
manuals, unsupported outcome claims, mutable references and omitted failures
with exact record IDs and evidence paths.

The `research_evidence_auditor` role performs a read-only review. Return findings
by severity, reproduction checks actually run, records covered and publication
readiness. Corrections are applied by the owning recorder/curator and rechecked.
