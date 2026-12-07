# Retained PCB8 first-band topology diagnostic

**Native execution FAILED at seam classification. Both archive readbacks passed. Body operations, native cap controls, leaves and cap coverage were not reached. Evidence publication is in progress; a separate actual hosted screenshot is still pending.**

## Question

Do the retained first-band vertices at z141 mm have a supported incident-face interpretation, and do two fixed axial leaves meet across the complete54.64 mm² L-shaped cap? This analysis reads two archived shapes from failed stage068. It does not rebuild the vehicle or measure installed screw clearance.

## Hypothesis

The z141 event might be a subdivision of constant clipped material at the plate/foot/upright construction boundary. The prescribed classifier did not qualify that interpretation. The historical068trace recorded only the first vertex Z; its XY, incident faces and Boolean ancestry were not recorded.

## Inputs and assumptions

The [registered scope](../evidence/mechanical-pcb8-topology-069/preregistration/scope.json) and [reviewed protocol v2](../evidence/mechanical-pcb8-topology-069/preregistration/protocol-v2.json) remain fixed. Their SHA-256 values are da0da2a10386af34c7a4d58a8245c009b68ef7c1591c9b6b983836bebc7b0dde and581cee822482c60481e426cbd092fda8f6d11910a0d1eef1789e6749d5003118.

Sourcef0084c65b106d50131f7475c396ad88f947b06f7 preserves the original failed068archives. Only the clip and independent oracle first-band BREP/state pairs were restored for measurement. The21-input [pinset](../../configs/dispatch/native-pcb8-topology069-attempt01-inputs.json) binds16historical inputs, the new collector/helper, scope, protocol and58-package CAD lock. The15,029,673-byte frozen056descriptor is an integrity input; the original vehicle/tray constructors were not imported or rerun.

This stage selects no new parts. The approved single GEA352S60X6GT3500mAh standard2S pack and provisional RedcatAscent-18HSbrushed baseline are unchanged. Actual donor mounting and suspension geometry remain unmeasured. The custom PCB8 tray geometry retains the original056/068source definitions.

## Procedure

The collector and native measurement helper are frozen at sourceb194bdd6373294b37d7e50dd21f618494fe625e7, main SHA0355c3db8e5c8af250d9a4ab23907a56407487ad92ce4e67412c15d6396849c6 and helper SHAb551ebe8594d8b37db0812620ced54afb79380782d1592b64749cf4c6ac97dbb. [Full guarded software validation47897321916](https://github.com/pwdel/autonomous-crawler-lab/actions/runs/47897321916) passed7wrapper/77combined(twohistoricalnative skips)/120dispatcher tests and subsidiary suites, source and visual audits, and107-page build before execution. The earlier missing-module, fixture, focused-guard, source-map and missing-route failures remain preserved under preregistration with their original provider archives and source checkpoints.

One new markerf58cc9c0c091f7ac962f5ca289709ba86b14af4f added only the native069request to that reviewed parent. [Hosted run47899067762](https://github.com/pwdel/autonomous-crawler-lab/actions/runs/47899067762), job146909402636, is the sole native attempt. Its [history receipt](../evidence/mechanical-pcb8-topology-069/attempt01/workflow-history.json) accepted the first push. All three phases used the pinned Research Workflow0.8.0dispatcher and default shared host state with fresh admission and locked run. The policy retained6GiB disk floor,2048MiB available-memory floor, one job,4096MiB process-group RSS limit,1536MiB owned scratch,720s phase limit and4MiB process-output cap. The collector had a hard240s child timeout and8MiB stored/4MiB gzip/32MiB per-case expanded/96MiB total expanded limits, including128KiB reserved terminal space. No guard or tolerance was relaxed.

The actual private native runtime was Python3.11.15/build123d0.13.0/cadquery-ocp-novtk8.0.1.1.0, all58locked package versions verified, with MKL/OMP/OpenBLAS thread limits1. See the original [manifest](../evidence/mechanical-pcb8-topology-069/attempt01/manifest.json), [toolchain](../evidence/mechanical-pcb8-topology-069/attempt01/toolchain.json) and [runtime source](../evidence/mechanical-pcb8-topology-069/attempt01/native-runtime-source.json). The launcher used Python3.12.3 on GitHub-hosted Ubuntu24.04/image20261129.29.1. These versions differ from the later lightweight diagram generator recorded in its own provenance.

The protocol requires exact archive readback, stable restored observations, complete native occurrence censuses and literal native ownership before classification. Only after that gate may it run eight ordered parent/leaf material operations, four genuine native face-set method controls and six directed actual-cap families with intra-set overlap checks. The fixed split is138–141/141–141.1mm. Every cap uses |area−54.64mm²|×3.1mm≤1e−6mm³; the thin upper leaf does not weaken that bound.

## Observations and raw results

The [original summary ZIP](../evidence/mechanical-pcb8-topology-069/attempt01/provider-summary.zip) is22,677bytes, artifact16095258716, SHA-2560f859d2995875f7964cedbc4b435c514dbe043044342ed00fed0c4d2e272e044. The [original stage ZIP](../evidence/mechanical-pcb8-topology-069/attempt01/provider-stage.zip) is88,930bytes, artifact16095641503, SHA-256f70a570617c155736c34d0e66769ea5358493019198b6686b800f5077be87187. Provider hashes, safe paths, ZIP CRCs and every indexed stage file were verified. All11stage files total85,444bytes; four gzip records expand to349,723bytes. The [verification receipt](../evidence/mechanical-pcb8-topology-069/attempt01/verified-terminal.json), [index](../evidence/mechanical-pcb8-topology-069/attempt01/result-index.json) and [acquisition](../evidence/mechanical-pcb8-topology-069/attempt01/acquisition.json) retain those checks. Raw evidence was committed at2954d370abeae7818fa3ea62092cc6dc867d9928 before display authoring.

Both parents passed exact serialized readback and strict properties, with no changed native fields. The clip census retained10faces/48coedge uses/96vertex occurrences; the oracle retained8/36/72. Both before/after census states match and report stable observations with no census errors. Complete count reconciliation passed before the classifier. Literal per-face ownership success is inferred from the reviewed source/error boundary; separate Boolean owner-answer receipts were not written.

Three retained clip vertex groups lie inside the parent Z interval: V0=(22,193.25,141), V5=(22,194.25,141), V6=(26.1,193.25,141), in mm. These are current069observations, not the unidentified first historical vertex. Only edges E5 and E6 have both endpoints in that set. E6 satisfies the frozen edge criterion and matches V0/V6. E5 has same-plane incident support and opposite coedge uses, but its L-shaped face0 extends to z138 elsewhere on the x22wall. The sorted face spans are[138,141] and[138,141.1]; the prescribed second-face minimum test expects141. Its3mm residual exceeds1e−6mm, leaving V5 unmatched. The classifier therefore fails `internal == matched`. See the evidence-backed [analysis](../evidence/mechanical-pcb8-topology-069/analysis/seam-incidence.md) and [field-level data](../evidence/mechanical-pcb8-topology-069/analysis/seam-incidence.json).

The terminal error is `ValueError: Unqualified or ambiguous retained seam incidence`. `historical_interpretation` remains `inconclusive`; historical first-vertex XYZ and Boolean ancestry remain null. `body_operations` and `qualified_controls` are empty; `continuity_qualified` and `eligible_final_verdict` are false. No leaf, cap, new directed material or target-clearance conclusion is earned.

Inputs and installation succeeded in0.687s and28.789s. The execution phase exited1after6.514s, rather than a resource stop. Its recorded endpoint group RSS is456,646,656bytes; this is not a peak measurement. Independent scratch/process cleanup inventory was not recorded. [Phase receipts](../evidence/mechanical-pcb8-topology-069/attempt01/execution-checkpoint.json) retain the actual job IDs, telemetry and limits.

## Failures and exclusions

The scientific execution is finished and failed at the frozen seam classifier. It is not retried; its controller is permanently observe-only. A later scientific execution needs a new registered stage and reviewed source. The original068failure and all software failures remain preserved. This stage does not include a full two-arm coupon, the other five profiles,13tray+1screw witnesses,11external bearings, installed target clearance, vehicle reconstruction, manufacturing or physical acceptance.

Evidence analysis and publication remain in progress until an engineering figure and a distinct actual hosted screenshot are reviewed and registered. No screenshot is asserted here. This pending publication work does not imply that the native job is still running or that its criterion passed.

## Interpretation

The retained data explain the rejection: the prescribed test uses a whole-face Z minimum, whereas the actual incident wall face is L-shaped. They support a separate question about local signed trim sidedness along the same fixed edge. They do not establish that alternative criterion, complete material equivalence,3Dcontinuity, cap coverage or historical Boolean ancestry. The failed069criterion is not retrospectively passed.

## Limitations

Historical first-vertex XY and Boolean ancestry remain unknown. Four new native face controls and all leaf/cap comparisons were unreached. Peak memory, independent cleanup inventory, strength, service access, strict STEP, manufacturing, production review, actual donor geometry and loaded-platform acceptance remain open. The single3500mAh standard2S battery remains approved; this diagnostic supplies no battery or vehicle fit qualification. The Docs-selected Lab import and both live resumed notices remain unchanged.

## Next steps

Review the raw-driven engineering diagram and replay, freeze their source and literal browser asset roster, then qualify a separate one-shot GitHub-hosted unbranded Chromium capture with actual proof-button, filter/reset and mobile checks. Register the genuine screenshot and finish the failed-stage publication through the guarded source/visual/build pipeline and MCP handoff. Only then select a later preregistered scientific question. All original fit, service, strict STEP, manufacturing, production-review, loaded-platform and final publication gates must pass before the original goal can be complete or its IN PROGRESS notices can be removed.

Capture preparation now has a literal six-asset/60,170-byte [manifest](../../configs/dispatch/capture-pcb8-topology069-attempt01-manifest.json) and byte-identical existing browser resource policy. Five Python route groups and three Node interaction groups passed [independent static review](../evidence/mechanical-pcb8-topology-069/preregistration/capture-test-review.json); their synthetic DOM/PNG fixtures are not actual browser or screenshot evidence. The original suites and an unexecuted fixture draft with its HOLD review are preserved. Hosted Node RED is required first; a failure there leaves the125Python dispatcher methods unexecuted. The production capture path is unchanged, with no069capture route, controller, request or run.

Actual [hosted Node regression47904454234](https://github.com/pwdel/autonomous-crawler-lab/actions/runs/47904454234) passed the nine earlier replay tests and failed all three new proof groups. It observed the old select-reset path without actual reset/proof-button clicks, and missing proof/mobile rejection. The original15,026-byte [artifact and exact source checkpoint](../evidence/mechanical-pcb8-topology-069/preregistration/capture-node-red.json) are preserved. Some nested adverse cases and the125Python dispatcher methods were not reached. A driver-only implementation then passed [independent review](../evidence/mechanical-pcb8-topology-069/preregistration/capture-driver-review.json) for the exact frozen viewer: actual reset/proof clicks, visible structured digest proof, one additional verified census GET per context, and retained desktop output on mobile failure. Its asynchronous guarantee is scoped to that pinned viewer's single immediate request, rather than arbitrary future page scripts. Hosted Node GREEN and actual Python route RED remain pending; backend/workflow and all display/input pins are unchanged. No actual browser capture has run.
