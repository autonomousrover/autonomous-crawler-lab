---
name: milestone-mapping
description: Use when classifying engineering evidence graph nodes, identifying product or system milestones, or reviewing whether completed research demonstrates a finished capability.
---

# Map engineering milestones

Read repository guidance, the historical register and
`../../references/milestone-contract.md`. Resolve this plugin's root two levels
above the skill folder. Inspect requirements and the actual results supporting
each proposed milestone; name missing evidence explicitly.

1. Define the finished-product target, its systems and bounded subsystems in
   `research/hierarchy.json`. Give every target an outcome, stable ID, parent,
   explicit navigation order and acceptance gates.
2. Classify every historical node as evidence, integration, reference or
   breadcrumb. Record target associations and the deliverable-based rationale.
   Leave its original execution status, dates and evidence kind intact.
3. For each gate, specify the criterion, required evidence kind, verdict,
   supporting research IDs and result-based rationale. Keep untested gates pending.
   Simulation completion supports only its modeled scope. Use physical acceptance
   for systems and field acceptance for the finished product.
4. Run `python3 PLUGIN_ROOT/scripts/milestones.py --root ROOT validate`. Review
   derived readiness and every unresolved gate. Build and inspect the target
   graph, a system page and its supporting records.

Return the classification coverage, product/system targets, readiness and next
unmet acceptance gate. Higher scope and recent execution are separate facts.
The `engineering_milestone_curator` owns target definitions; the
`engineering_evidence_classifier` proposes classifications. One integration
owner writes shared hierarchy data.
