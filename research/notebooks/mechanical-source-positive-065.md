# Frozen PCB8 positive-overlap preservation

## Question
Can the unchanged pair-local method retain the original positive overlap for the exact frozen PCB8 tray and contact-post screw without changing either original or translated endpoint state?

## Hypothesis
The accepted positive Common volume should agree with archived 0.011918107087989722 mm³ within 1e-7 + 1e-6 times that magnitude, or 1.1191810708798972e-7 mm³. The pair threshold remains 1e-6 mm³. The raw result must be valid and dimensionally coherent, with unchanged native flags, placement, BREP fingerprints and full properties. This checks preservation of one modeled collision, not clearance.

## Inputs and assumptions
The [preregistered method](../evidence/mechanical-source-positive-065/preregistration/method-plan.md) fixes producer, packet, exact pair and argument order. The host verified 11 current source hashes, 30 immutable producer/packet identities and all 58 actual CAD package pins. The pair is PCB8/PCB8-tray[0] followed by dock/PCB8-post0-screw[0]. Historical source geometry, parts, manuals and the single approved 3500 mAh standard 2S battery are unchanged. No physical measurement, procurement or charging occurred.

## Procedure
The sole native run was [47820536880](https://github.com/pwdel/autonomous-crawler-lab/actions/runs/47820536880), job 146633593214, on GitHub-hosted Ubuntu 24.04. Marker 2c6e6bc33f683ac69959654d1b3276fc67df258d had parent 1f495b1b800eb099cafb0203f6c62540147fbb17. Python 3.11.15, build123d 0.13.0 and OCP 8.0.1.1.0 ran with all 58 pins and one OMP/OpenBLAS/MKL thread. The unchanged core retained owners and unique root occurrences, verified the shared-topology translation and inverse, and queried Common once in original argument order. No analytic case, other pair, global query, copying, clipping, containment or state setter ran; compressed STEP bytes were hashed only.

A separate [recorded viewer capture](../evidence/mechanical-source-positive-065/capture-attempt03/capture-audit.json) ran later in 47842759969, job 146710675818, with source marker 289267210062367283db7cad83ccc092f4c8e84c. It displayed the preserved native result and did not execute native geometry.

## Observations and raw results
The [original manifest](../evidence/mechanical-source-positive-065/attempt01/manifest.json) and independent audit retain the native result. Common volume was 0.011918107088027126 mm³; absolute difference was 3.7404107589011915e-14 mm³, within the registered preservation limit. Both original and translated endpoints retained identical state, with Free=false. The raw valid dimension-3 Compound contained one Solid, one Shell, five faces and five wires. The 4,938-byte [Common BREP](../evidence/mechanical-source-positive-065/attempt01/pcb8-positive-common.brep) has SHA-256 4a9c47cb462f6f05839372f85b1934c70a331eb3551ec2eb0ed2d8e8a1fd0b52. The original full JSON and provider archive parts are preserved without changing their producing versions.

Fresh admission and locked default-shared reservations passed for inputs, installation and execution. These phases took 3.028, 26.461 and 5.382 seconds. Native terminal RSS was 533,712,896 bytes, not a peak. The unchanged policy retained 720 seconds, 4096 MiB RSS, 1536 MiB owned scratch, 6 GiB disk floor, 2048 MiB available memory, 4 MiB logs and one job.

The distinct actual [desktop screenshot](../evidence/mechanical-source-positive-065/capture-attempt03/065-desktop.png) is 1440 × 1441 pixels and SHA-256 56eebff751b735ffe11f6de799504d61b6ea5847e0257c1a1c5c98a8949b37d6. It was captured at 2026-12-07T14:31:22.378Z using Playwright Core 1.65.2, sandboxed unbranded Chromium 161.0.8206.0 and Node 26.13.1 on hosted Ubuntu 22.04. All five rows, three fetched raw files and six served assets totaling 496,581 bytes verified. The positive-volume filter and reset passed on desktop and the 390 × 844 mobile check. The [visual audit](../evidence/mechanical-source-positive-065/capture-attempt03/visual-audit.md) found the result and unresolved collision readable, with minor column word wrapping. Capture terminal RSS was 943,853,568 bytes, not a peak. Native and later capture provenance remain separate.

## Failures and exclusions
Capture attempt 01, run 47823621890, stopped before admission on a complete valid empty history listing; the same run appeared later. Its upstream cause is unknown. [Attempt 02](../evidence/mechanical-source-positive-065/capture-attempt02/provenance.json), run 47827973903, stopped before admission on HTTP 403, with no retained response body or rate headers. Neither produced an image or ran native code. All original failure archives, rejected source candidates, RED fixtures and observation corrections remain preserved. Reviewed isolated job-token history access passed hosted GREEN 47840433715 before attempt 03. No executed controller was repeated.

Per-subshape status retrieval in the native run produced 66 binding conversion errors and one missing-status-object error. These are retrieval gaps, not native status codes; aggregate validity passed. No separate post-job scratch inventory or peak RSS was retained. The failed 064 analytic gate remains failed. This standalone result does not qualify the global Boolean method or any other source pair.

## Interpretation
The bounded positive-preservation hypothesis passed and its figure plus distinct actual screenshot are now verified. The PCB8 tray and screw still have a modeled collision requiring redesign. Completing this record does not pass corrected clearance, vehicle fit or final acceptance.

## Limitations
The native result is model evidence, not a fabricated assembly or physical load test. Native bore/seat/web, tolerance stack, PCB8 successor relief, full wired extraction and original manufacturing/production/load gates remain open. The later screenshot depicts the preserved result; it does not repair the collision or replace historical software evidence.

## Next steps
Qualify the explicit PCB8 relief through native protected-material and clearance witnesses, then complete the full service and original final gates. Preserve failed branches, source manifests, original positive overlap and working public demonstrations. Keep the engineering IN PROGRESS notices until the original deliverables and final live verification pass. Do not repeat native065 or any of its three executed capture controllers.
