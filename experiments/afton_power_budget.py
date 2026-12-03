"""Explicit, uncalibrated rover rail allocations returned at the common DC bus.

Motor demand, solar conversion and battery charge/discharge losses are external.
The caller supplies periodic compute phase; this module does not advance clocks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'configs/afton72/power-budget.json'
STATES = ('driving', 'parked_awake', 'sleep', 'boot', 'shutdown', 'holding',
          'sensing', 'image_processing', 'wifi_transfer')
PHASES = ('boot', 'run', 'shutdown', 'off')


def load_budget(state, compute_phase='run', compute_mode='always', params=None):
    """Return disjoint bus-side components and total_w for one operating state.

    ``params`` is a flat partial override of JSON ``parameters``. Controller mode
    is awake or coordinated. Compute mode is always, periodic or off; explicit
    phase is honored in the first two so the mission can command safe transitions.
    Sleep always opens the compute switch; boot/shutdown states force that phase.
    ESC, steering and holding allocations are already bus-side electrical W.
    """
    p = json.loads(CONFIG.read_text())['parameters']
    if params:
        unknown = set(params) - set(p)
        if unknown:
            raise ValueError(f'Unknown power parameters: {sorted(unknown)}')
        p.update(params)
    if state not in STATES or compute_phase not in PHASES:
        raise ValueError('Unknown operating state or compute phase')
    if compute_mode not in ('always', 'periodic', 'off'):
        raise ValueError('Unknown compute mode')
    if p['controller_mode'] not in ('awake', 'coordinated'):
        raise ValueError('Unknown controller mode')
    for name, value in p.items():
        if name == 'controller_mode':
            continue
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(f'{name} must be finite and nonnegative')
    for name in ('compute_efficiency', 'aon_efficiency'):
        if not 0 < p[name] <= 1:
            raise ValueError(f'{name} must be in (0, 1]')
    asleep = state == 'sleep'
    if asleep or compute_mode == 'off':
        compute_phase = 'off'
    elif state in ('boot', 'shutdown'):
        compute_phase = state
    controller = (p['controller_sleep_w'] if asleep else
                  p['controller_coordinated_day_w'] if p['controller_mode'] == 'coordinated'
                  else p['controller_awake_w'])
    components = {
        'controller_bus_w': controller / p['aon_efficiency'],
        'compute_bus_w': p[f'pi_{compute_phase}_w'] / p['compute_efficiency'],
        'carrier_bus_w': p['carrier_sleep_w' if asleep else 'carrier_active_w'] / p['aon_efficiency'],
        'reserve_leakage_bus_w': p['reserve_leakage_w'],
        'pi_bleed_bus_w': 0.0 if compute_phase == 'off' else p['pi_bleed_w'] / p['compute_efficiency'],
        'esc_bec_bus_w': 0.0 if asleep else p['esc_bec_idle_w'],
        'steering_bus_w': p['steering_increment_w'] if state == 'driving' else 0.0,
        'holding_bus_w': p['holding_w'] if state == 'holding' else 0.0,
        'motor_bus_w': 0.0,
    }
    return dict(state=state, compute_phase=compute_phase, compute_mode=compute_mode,
                components=components, total_w=sum(components.values()),
                motor_boundary='Excluded; mission engine adds route motor electrical W')


def run(output):
    """Record state allocations after integration owner preregisters this stage."""
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Refusing to overwrite prior budget evidence')
    output.mkdir(parents=True, exist_ok=True)
    rows = [load_budget(state) for state in STATES]
    (output / 'budget.json').write_text(json.dumps(rows, indent=2) + '\n')
    # Simple static scientific figure; all dimensions and units explicit.
    bars = []
    for i, row in enumerate(rows):
        y = 65 + i * 38
        bars.append(f'<text x="12" y="{y+18}">{row["state"]}</text>'
                    f'<rect x="180" y="{y}" width="{row["total_w"]*60:.3f}" height="25" fill="#267986"/>'
                    f'<text x="{190+row["total_w"]*60:.3f}" y="{y+18}">{row["total_w"]:.3f} W</text>')
    (output / 'power-budget.svg').write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="480" viewBox="0 0 1000 480">'
        '<rect width="1000" height="480" fill="#fff"/><g font-family="sans-serif" font-size="14" fill="#18353c">'
        '<text x="12" y="25" font-size="20">Assumed DC bus power by state; route motor excluded</text>'
        '<text x="12" y="48">Always-awake compute reference; sleep switches compute off. No measured hardware acceptance.</text>'
        + ''.join(bars) + '<text x="180" y="450">Bar scale: 60 px per W; values include rail conversion once.</text></g></svg>')
    tracked = ['experiments/afton_power_budget.py', 'configs/afton72/power-budget.json',
               'research/sources/afton72/input-audit.md', 'tests/test_afton_power_budget.py']
    manifest = dict(executed_at=datetime.now(timezone.utc).isoformat(),
                    source_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                    runtime=dict(python=platform.python_version(), platform=platform.platform()),
                    inputs={path: hashlib.sha256((ROOT/path).read_bytes()).hexdigest() for path in tracked},
                    outputs={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in output.iterdir()},
                    command='python -m experiments.afton_power_budget --output ' + str(output),
                    evidence_boundary='Assumed allocation analysis, not measured currents')
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.output)
