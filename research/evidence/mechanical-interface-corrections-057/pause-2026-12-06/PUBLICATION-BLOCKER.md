# Checkpoint publication blocked

Requested notice: **IN PROGRESS — checkpoint saved; work paused**, updated December 6, 2026 (America/Chicago).

The authoritative Docs main and current Pages source are `fcbbf05f1bf59898b4d723ec53ba5460af673c90`. Its `.github/workflows/research.yml` performs full Docs/Lab checkout, Python setup, npm installation, full validation and `scripts/package_pages.py` without Research Workflow v0.8 admission or supervised run checkpoints. This was checked from the actual published commit through the GitHub contents API. The Lab's new guards do not cover that separate production workflow.

Publishing this checkpoint through that pipeline would bypass the user's explicit resource-guard requirement. Bringing the production deployment under those guards requires further pipeline implementation. The user directed: if publication is blocked, save the checkpoint and pause rather than expand implementation. Therefore no Docs main change, deployment or new research run was started. The existing published pages, demonstration dependencies and archives remain untouched. No live progress notice is claimed.

`progress-notice.html` is the concrete proposed notice, not a deployed page. Apply it prominently to the current `engineering/solar-cad.html` and/or current `engineering/interconnect/index.html` via their canonical builder/derivative workflow after the guarded production path is available. Preserve all existing viewer code/data, controls, routes, showcase selections and immutable archive bytes. Do not merge the unfinished Mechanical R2 publication branch merely to display a notice. Keep the current Docs-selected Lab import.

On resumption, the notice must say that work has resumed and carry that date. Retain **IN PROGRESS** until the original deliverables and final verification are complete. Use the normal validation, <=900 MB package and Pages deployment checks, and verify the exact live notice and preserved demonstrations. Then hand the published refs to the research MCP maintainer.
