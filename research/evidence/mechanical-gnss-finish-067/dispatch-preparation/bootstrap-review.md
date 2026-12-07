# Guarded workflow and shell bootstrap review

**Spec and quality PASS for this boundary.** Workflow SHA-256 `7c8670fec29533edcc65344baf69f099de866eafdd7eefce618ddcf634f978ff` and shell SHA-256 `4287c7c8e70cdd074b5ca6894c6b63a770250d8182011bb899f0f6f5af4c7165` matched. The first-creation push and exact request checks are intact. Capture attempt 03 selects Ubuntu 22.04 and GNSS 067 selects Ubuntu 24.04. Prior runner selectors and upload paths are retained.

The shared job token now has `actions: read` and `contents: read` across all invocations of the job. The dedicated history environment value is populated only for the two exact new refs and is empty for older routes. Checkout credential persistence remains false. The change adds no write permission.

The trusted shell disables tracing before expanding the token, copies it to a local unexported variable and unsets the original before any interpreter probe. Only the final `exec` receives a nonempty token. In the no-interpreter path, shell diagnostics contain no credential and the child processes have no token variable. Same-step Python stripping and endpoint checks are deferred to the full dispatcher review.

No jobs, tests or source changes were made during this review. The earlier hosted RED and full integration GREEN are separate checkpoints.
