# Authenticated bootstrap startup resolution

**Spec and quality PASS.** The authenticated final exec now uses `-B -E -s`. Python ignores inherited PYTHON environment hooks and skips the user-site directory for the token-bearing path. The script-directory imports still resolve normally. Earlier probes retain `-I` without the token, and the legacy final exec keeps `-B`. The fake-interpreter fixture checks the exact authenticated flags and credential scope without logging the token. The dispatcher, workflow and approved pinset are unchanged from the prior review.

This resolves the startup finding. Full hosted validation remains pending, and no native or browser job ran during this review.

## Reviewed SHA-256 values

- `tools/dispatch-mechanical-r2/select_hosted_python.sh` — `d3d4525eeb804ef8e6fe79cd75db276998f0a8fe295e8ddcf6ece48b9fa5860d`
- `tools/dispatch-mechanical-r2/hosted_dispatch.py` — `445b3c2efb12a7b40111b9d36a7105d96030edc9a2bdb76bedd63f3a2ee2c412`
- `.github/workflows/mechanical-r2-dispatch.yml` — `7c8670fec29533edcc65344baf69f099de866eafdd7eefce618ddcf634f978ff`
- `tests/test_mechanical_r2_dispatch.py` — `3230ce67d6bf7087c0109bf67857f27987d2dc8cbc155af7a48876a8122785e3`
- `configs/dispatch/native-gnss067-attempt01-inputs.json` — `9194152160cf530c99e5adbb6a119d4a357ea7c9d8b790677beeeb52b09ab587`
