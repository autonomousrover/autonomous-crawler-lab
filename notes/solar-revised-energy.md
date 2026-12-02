# Revised antenna daily-energy sensitivity — stage026

Status: implementation and protocol prepared; **registered case execution has not started**. The integration owner must commit the new protocol, wrapper, tests and source bundle and provide the full registration commit before execution. No physical hardware has been tested or charged.

This stage preserves all127 stage016 schedule identities with a nominal **+0.066 W** increment while GNSS is on, and preregisters12 additional selected cases at+0.033/+0.100 W:139 unique case IDs total. The finite-store ledger and interactive trace viewer reuse the unchanged `experiments/solar_energy.py`; its SHA-256 is `f67cd70360736baf3147c28878e357533b3a97fde9b7a04e8b9bb43375916f39`. The new wrapper copies protocol loads before delegating to that model. Earlier code, configurations, results and interpretation are not rewritten.

The increment comes from3.3 V×(30−10)mA. The selected Maxtena M1575HCT-15A-SMA has manufacturer typical30 mA at3.3 V; the old10 mA was a model input. The SparkFun v1.0 antenna feed includes33 Ω, giving approximately2.21 V at30 mA with nominal3.3 V receiver input before bead/coax loss. Actual antenna current and gain at that bias, worst-case current, receiver gain configuration and installed reception remain unverified. The lower and upper increments are hypothetical sensitivity points, not component tolerance bounds. Full primary evidence, revisions and byte hashes are in `research/sources/solar-revision-2026-12-02/`.

Nominal controller loads become0.316 W for daytime coordinated-sleep schedules and0.916 W for awake schedules, including awake nights. Coordinated night sleep remains0.03 W and assumes the GNSS VCC and bias are actually switched off; software standby alone does not demonstrate this. With12 h synthetic daylight this adds0.792 Wh of requested daily load for a coordinated-sleep schedule or1.584 Wh for a fully awake schedule, before converter and finite-storage effects. At the lower/upper sensitivity points those requested increments are0.396/1.200 Wh and0.792/2.400 Wh respectively.

The139 cases retain the inherited5.55 Wh battery,20% scheduling reserve, separate finite capacitor store, conversion costs, synthetic6–18 h sine daylight, expected-STC2.21/4.98 W panel ratings, input-shade/orientation/temperature factors, and0/0.15/0.375 A hypothetical charge-cap profiles. The OEM-unknown charge-inhibited controls remain. The unchanged6/12/20 W motion-load sensitivities are **uncoupled from revised mast/antenna mass and from dynamics**. These inputs do not establish motor energy, current, range, slope capability, electrical safety or autonomy.

Validation before preregistration: new limiting tests first failed because the wrapper was missing; after implementation, `/private/tmp/crawler-execution-venv/bin/python -m unittest tests.test_solar_revision_energy tests.test_solar_energy` passed18 tests. New tests verify zero-increment trace equivalence with the original model, exact daytime and awake-night requested-energy increments, unchanged coordinated night sleep, copied inputs, rejection of invalid increments, finite dark-store depletion with retained unmet demand, ledger conservation and the original model byte hash. Only synthetic fixtures were executed.

After registration the planned command, run from the lab root, is:

```text
/private/tmp/crawler-execution-venv/bin/python experiments/solar_revision_energy.py --registered-commit <full-registration-commit> --output results/solar-revised-energy
```

The runner verifies committed source/input bytes, registration membership and all frozen source hashes before creating results, refuses a nonempty output directory, and writes all compressed raw traces, copied protocol, summary, plot, offline HTML viewer and a version/time/hash/command manifest. A separate real browser screenshot is still required for publication; the simulator cannot substitute for it. Failure schedules and unmet requested demand must be retained.
