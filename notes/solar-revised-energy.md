# Revised antenna daily-energy sensitivity — stage 026

Status at preregistration: implementation and protocol prepared; **registered case execution had not started**. The integration owner must commit the new protocol, wrapper, tests and source bundle and provide the full registration commit before execution. No physical hardware has been tested or charged.

This stage preserves all 127 stage 016 schedule identities with a nominal **+0.066 W** increment while GNSS is on, and preregisters12 additional selected cases at+0.033/+0.100 W:139 unique case IDs total. The finite-store ledger and interactive trace viewer reuse the unchanged `experiments/solar_energy.py`; its SHA-256 is `f67cd70360736baf3147c28878e357533b3a97fde9b7a04e8b9bb43375916f39`. The new wrapper copies protocol loads before delegating to that model. Earlier code, configurations, results and interpretation are not rewritten.

The increment comes from 3.3 V×(30−10)mA. The selected Maxtena M1575HCT-15A-SMA has manufacturer typical 30 mA at 3.3 V; the old 10 mA was a model input. The SparkFun v1.0 antenna feed includes 33 Ω, giving approximately 2.21 V at 30 mA with nominal 3.3 V receiver input before bead/coax loss. Actual antenna current and gain at that bias, worst-case current, receiver gain configuration and installed reception remain unverified. The lower and upper increments are hypothetical sensitivity points, not component tolerance bounds. Full primary evidence, revisions and byte hashes are in `research/sources/solar-revision-2026-12-02/`.

Nominal controller loads become 0.316 W for daytime coordinated-sleep schedules and 0.916 W for awake schedules, including awake nights. Coordinated night sleep remains 0.03 W and assumes the GNSS VCC and bias are actually switched off; software standby alone does not demonstrate this. With 12 h synthetic daylight this adds 0.792 Wh of requested daily load for a coordinated-sleep schedule or 1.584 Wh for a fully awake schedule, before converter and finite-storage effects. At the lower/upper sensitivity points those requested increments are 0.396/1.200 Wh and 0.792/2.400 Wh respectively.

The 139 cases retain the inherited 5.55 Wh battery,20% scheduling reserve, separate finite capacitor store, conversion costs, synthetic 6–18 h sine daylight, expected-STC 2.21/4.98 W panel ratings, input-shade/orientation/temperature factors, and 0/0.15/0.375 A hypothetical charge-cap profiles. The OEM-unknown charge-inhibited controls remain. The unchanged 6/12/20 W motion-load sensitivities are **uncoupled from revised mast/antenna mass and from dynamics**. These inputs do not establish motor energy, current, range, slope capability, electrical safety or autonomy.

Validation before preregistration: new limiting tests first failed because the wrapper was missing; after implementation, `/private/tmp/crawler-execution-venv/bin/python -m unittest tests.test_solar_revision_energy tests.test_solar_energy` passed 18 tests. New tests verify zero-increment trace equivalence with the original model, exact daytime and awake-night requested-energy increments, unchanged coordinated night sleep, copied inputs, rejection of invalid increments, finite dark-store depletion with retained unmet demand, ledger conservation and the original model byte hash. Only synthetic fixtures were executed.

After registration the planned command, run from the lab root, is:

```text
/private/tmp/crawler-execution-venv/bin/python experiments/solar_revision_energy.py --registered-commit <full-registration-commit> --output results/solar-revised-energy
```

The runner verifies committed source/input bytes, registration membership and all frozen source hashes before creating results, refuses a nonempty output directory, and writes all compressed raw traces, copied protocol, summary, plot, offline HTML viewer and a version/time/hash/command manifest. A separate real browser screenshot is still required for publication; the simulator cannot substitute for it. Failure schedules and unmet requested demand must be retained.


## Executed registered results

On 2026-12-02, the integration owner explicitly authorized all 139 cases from registration commit `0968301dc845d7f25a7bc9d1ba5c6fefe4f0826c`. Exact execution command from the lab root:

```text
/private/tmp/crawler-execution-venv/bin/python experiments/solar_revision_energy.py --registered-commit 0968301dc845d7f25a7bc9d1ba5c6fefe4f0826c --output results/solar-revised-energy
```

The runner recorded start 2026-12-02T21:01:53.143888+00:00 and finish 21:02:01.743851+00:00. Versions were Python 3.11.15, NumPy 2.4.6 and Matplotlib 3.11.2 on macOS 26.6.2 arm64. Before running, the wrapper checked all frozen inputs and source bytes and the registered stage 026 ID. Matplotlib initially reported an unwritable default cache and built its font cache in its automatic writable temporary directory; rendering completed without changing any source or input.

| Additional antenna load when GNSS on | Registered cases | Full schedule energy available | Retained unmet-demand cases | Complete and nondepleting battery |
|---|---:|---:|---:|---:|
|0.033 W sensitivity|6|4|2|2|
|0.066 W nominal|127|17|110|8|
|0.100 W sensitivity|6|4|2|2|
|Total|139|25|114|12|

These are case counts, not independent trials or probability estimates. Comparison/control identities remain present even when schedules are equivalent. Complete 24-hour schedules that end below their initial battery energy are not indefinitely sustainable, and even nondepleting synthetic schedules do not establish field autonomy. The nominal set loses one completion relative to stage 016: `revised-P126-poor-orientation`. All other inherited load, solar, storage and charge-inhibition assumptions remain. The six-case extreme sensitivities were deliberately selected; their fractions must not be compared as if they sampled the entire 127-case grid.

The offline `results/solar-revised-energy/index.html` consumes the actual recorded traces (every tenth display point, with full 30-second CSVs retained). `energy-comparison.png` displays nominal no-panel/P126/P105 showcase schedules; visual inspection found readable labels, axes and failure demand. `summary.json`, copied `inputs.json`, 139 compressed CSVs and the original execution `manifest.json` preserve the evidence. A separate browser screenshot remains a publication task for the integration owner.

A post-run read-only audit is retained as `results/solar-revised-energy/verify-results.py` and its actual output `verification.json`. Reproduce it with:

```text
/private/tmp/crawler-execution-venv/bin/python results/solar-revised-energy/verify-results.py
```

All 143 original output artifact hashes, 6 registered input byte sequences and 27 registered source byte sequences matched. All 400320 raw rows across 139 cases were finite and within declared battery/capacitor storage bounds. Every row's source/store/load/loss ledger was checked; worst absolute per-step residual was 1.2108369862318114e-15 Wh and worst full-case residual was 8.633094239485217e-13 Wh, below the preregistered 1e-8 Wh tolerance. Full-schedule labels agreed with raw unmet demand, and all failed schedules were retained. Nominal paired requested-energy increments matched 0.792/1.584 Wh to within 1.311395436687235e-12 Wh. No integrator rerun was needed for this audit. The two audit files were added after execution and are recorded separately from the 143 original execution artifacts; the original manifest was preserved.

No source, input, tests, registry or earlier result was edited after registration. These results quantify the stated incremental power assumptions in the same uncalibrated daily-energy model. They do not validate antenna bias/gain, charging, CSI reliability, mast strength, branch protection, physical hill capability or a complete vehicle.
