<p align="center"><img src="https://raw.githubusercontent.com/pwdel/autonomous-crawler-docs/main/assets/logo.png" width="112" height="112" alt="Autonomous Crawler rover mark"></p>

# Autonomous Crawler Lab

Reproducible engineering experiments for a solar-assisted mini trail rover. Read the [published experiment notebook](https://autonomousrover.github.io/autonomous-crawler-docs/experiments/) or browse the [documentation repository](https://github.com/autonomousrover/autonomous-crawler-docs).

Version one assumes an **ESP32 primary controller, Wi-Fi, UART GNSS, and an externally switched Raspberry Pi secondary computer**. Cellular can later replace the transport while local control and freshness timeouts remain independent. No physical vehicle or electronics have been validated.

## Research organization

Use the [research register](research/README.md) for the historical stage notebooks,
commit-pinned evidence, exact tool versions, parts/manuals and the
[next measurement plan](research/roadmap.md). The
[directed research graph](https://autonomousrover.github.io/autonomous-crawler-docs/history/graph.html)
connects earlier evidence to later experiments and decisions. Original detailed
notes and executable models retain their established paths.

Run `python3 scripts/check_research.py` to audit stage coverage, immutable Git
artifacts, the recorded input hashes and the vendored plugin runtime. The
`research-workflow` plugin and five project agents support planning, notebook
recording, graph curation, Pages organization and evidence review.

## Interactive views

Open the [3-D simulation gallery](https://autonomousrover.github.io/autonomous-crawler-docs/visuals/) for recorded MuJoCo replay, kinematic navigation replay and an orbitable native KiCad board. Static rendered screenshots accompany each view. Export verification, source hashes and timing conventions are in [visual-replays](notes/visual-replays.md) and [PCB GLB](notes/pcb-3d.md). These are recorded model outputs, not browser physics or validated hardware.

## Executed experiments

The controller-centered program now starts with [EXP-001: command-state replay](research/notebooks/controller-command-replay-001.md):
eight scenarios and 466 event rows from an archived educational model. It is a
host software experiment, not a firmware or hardware test. Run
`node experiments/controller_protocol.mjs --output results/controller_protocol`
and `python3 -m unittest discover -s tests -p test_controller_protocol.py -v`.
The [next registered protocols](research/controller-program.json) cover Pi wake/power,
GNSS wiring, camera capture, edge/cloud processing and integrated interfaces.

| System | Tools and artifacts |
| --- | --- |
| Mechanics and terrain | MuJoCo rigid-body crawler; 21 grade/friction/root/payload cases; native MJCF, CSV and plots |
| Drive, steering and navigation | SciPy DC winding/rotor/traction/PI model; 7 drive cases, 8 navigation cases, 60 seeded trials and timeout bounds |
| Solar, battery and compute | pvlib plus energy ledger; 45 PV points, 28 battery cases, 8 duty cycles, 7 supervisor faults, 4 CPU schedules and 2 offloads |
| Electrical controls and rails | 8 real ngspice transient runs: motor disturbances, Pi inrush, undervoltage and independent interlocks |
| PCB integration | Routed KiCad connector carrier, pin/net map, schematic SVG, DRC report, copper SVG and STEP |
| Connected energy replay | 12 motor-trace / Pi-duty / panel combinations with conserved battery ledgers |

Read [mechanics](notes/mechanics.md), [drive and navigation](notes/drive-navigation.md), [energy and compute](notes/energy-compute.md), [electrical and PCB](notes/electrical-pcb.md), and [connected mission replay](notes/mission.md).

## Install and reproduce

Use Python 3.11 in an isolated environment:

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# macOS, official Homebrew package; Linux users can use their package manager
brew install ngspice
MPLCONFIGDIR=/tmp/crawler-mpl XDG_CACHE_HOME=/tmp/crawler-cache .venv/bin/python -m pytest -q
MPLCONFIGDIR=/tmp/crawler-mpl XDG_CACHE_HOME=/tmp/crawler-cache .venv/bin/python run_all.py
```

`run_all.py` executes mechanics, drive/navigation, energy/compute, real ngspice and coupled replay in order. It saves raw results, figures, summaries, executed input hashes and environment versions in `results/`. It updates the generated mission report. Experiments can also run individually with `python -m experiments.<name>`.

Install KiCad 10 separately for board regeneration. On this Mac, the official KiCad 10.0.8 app was copied into ignored `.tools/KiCad.app` after the system installer requested administrator access; ngspice 47 is installed through Homebrew. This 4.8 GB tool directory and `.venv` are not checked in. See the [PCB reproduction commands](notes/electrical-pcb.md#artifacts-and-reproduction) for KiCad's matching bundled Python, `pcbnew`, DRC and exports. Numerical Python and KiCad Python are separate environments.

MuJoCo is a macOS-supported rigid-body addition to the original tool shortlist; pvlib is the earlier proposed solar tool. These first models avoid requiring a full ROS/Gazebo or deformable-soil installation. Those are potential later fidelity upgrades rather than tools claimed to have run here.

## Read the boundaries

The stock crawler's motor constants, mass, payload, ESC input, suspension and usable battery capacity remain unmeasured. Models use declared assumptions. The DC motor, rigid-body, navigation, supervisor and energy models are separate experiments; the mission replay connects motor-energy traces to the energy ledger, not all dynamics in one digital twin.

The PCB is a **connector-only preliminary integration carrier**, not a fabricated controller or validated protection design. External regulator, watchdog/motor-stop, Pi power latch and off-domain buffering modules still need detailed design and bench tests. Its DRC report is evidence about board routing, not about system safety, footprints or manufacturability.

## Working process

Keep source parameters, raw data, notes and limitations together. Run tests and relevant simulations after model changes. Publish readable notes through the documentation repository's `scripts/build_reports.py`, using this lab's committed state as the source snapshot. Avoid committing tool installations or private site coordinates.

## Repository move

This repository moved from `pwdel` to `autonomousrover` on December 9, 2026.
Current repository and website links use the organization. Historical notebooks,
commit-pinned artifact URLs, import manifests and preserved showcase editions
retain their original provenance identities and hashes; GitHub redirects their
repository links. The documentation-selected lab commit is unchanged by the move.
