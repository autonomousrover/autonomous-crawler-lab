"""Preregistered route-only electrical sensitivity; no hardware acceptance.

Runs only from committed source/input bytes and refuses existing evidence.
The 108-case grid is two CAD masses x three traction x three rolling resistance
x three effective wheel torque values x raw/5m-smoothed route grades.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import subprocess

from experiments.afton_energy_drive import load_route, drive_point, energy_bound

ROOT = Path(__file__).resolve().parents[1]
INPUTS = [
    'experiments/afton_route_study.py', 'experiments/afton_energy_drive.py',
    'configs/afton72/mission.json',
    'results/afton/terrain/terrain_pipeline.json', 'results/afton/mission.json',
    'results/solar-routed-clearance/revision-P126-camera100-upright/payload-for-physics.json',
]
FRICTIONS = (.18, .3, .6)
ROLLING = (.03, .08, .15)
TORQUES = (.02, .04, .08)
GRADES = ('smoothed', 'raw')


def evaluate_case(route, config):
    """Traverse segments until first torque/traction failure, retaining diagnostics.

    All point curves are returned, but rows after the first failure are marked
    unreachable. Only reached segments and the first failed five-second attempt
    contribute energy/time. Recovery and parking are outside this route study.
    """
    distance = route[0]['s_m']
    duration = work_wh = 0.
    failure = None
    curves = []
    for point, after in zip(route, route[1:]):
        slope = point['slope_raw_rad'] if config['grade'] == 'raw' else point['slope_rad']
        drive = drive_point(slope, config['speed_m_s'], config['mass_kg'], config['drive'])
        reached = failure is None
        if reached:
            if drive['speed_m_s'] <= 0:
                failure = drive['status']
                dt = config['stall_timeout_s']
            else:
                dt = (after['s_m']-point['s_m'])/drive['speed_m_s']
                distance = after['s_m']
            duration += dt
            work_wh += drive['electrical_w']*dt/3600
        curves.append(dict(case_id=config['id'], s_m=point['s_m'], z_m=point['z_m'],
                           slope_deg=math.degrees(slope), reached=reached, **drive))
    summary = dict(route_complete=failure is None, distance_m=distance,
                   duration_s=duration, electrical_work_wh=work_wh,
                   failure_status=failure,
                   optimistic_full_route_bound=energy_bound(
                       route, config['mass_kg'], config['drive'].get('rolling_resistance', .08),
                       config['bound_efficiency']))
    return dict(parameters=config, summary=summary, curve=curves)


def run(output):
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Refusing to overwrite prior route-study evidence')
    # Source and actual input bytes must already be frozen in this commit.
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    sha = lambda b: hashlib.sha256(b).hexdigest()
    inputs = {}
    for name in INPUTS:
        current = (ROOT/name).read_bytes()
        frozen = subprocess.check_output(['git', 'show', source+':'+name], cwd=ROOT)
        if current != frozen:
            raise ValueError('Commit source and inputs before execution: '+name)
        inputs[name] = sha(current)
    config = json.loads((ROOT/'configs/afton72/mission.json').read_text())
    payload = json.loads((ROOT/INPUTS[-1]).read_text())
    masses = [('nominal', .6+payload['nominal_payload_kg']),
              ('conservative', .6+payload['conservative_payload_kg'])]
    route = load_route(ROOT)
    cases = []
    for (mass_name, mass), mu, crr, torque, grade in itertools.product(
            masses, FRICTIONS, ROLLING, TORQUES, GRADES):
        ident = f'{mass_name}_mu{mu:g}_crr{crr:g}_t{torque:g}_{grade}'
        case = dict(id=ident, mass_profile=mass_name, mass_kg=mass,
                    grade=grade, speed_m_s=config['speed_m_s'],
                    bound_efficiency=config['bound_efficiency'],
                    stall_timeout_s=config['stall_timeout_s'],
                    drive=config['drive'] | dict(friction=mu, rolling_resistance=crr,
                                                 wheel_stall_torque_nm=torque))
        cases.append(evaluate_case(route, case))
    output.mkdir(parents=True, exist_ok=True)
    data = dict(experiment_id='afton-route-energy-036', cases=cases, assumptions=[
        'Assumed 0.6kg glider added once to the exact P126 nominal/conservative CAD payload.',
        'Independent effective four-wheel DC actuators; no measured motor, gearing, efficiency or soil properties.',
        'Horizontal chainage speed and surface shaft work are converted consistently.',
        'Raw adjacent0.5m slopes and recorded5m slopes are separate sensitivities, not wheel contact geometry.',
        'First stall/slip terminates route progress after one bounded5s attempt; subsequent point curves are unreachable diagnostics.',
        'No electronics, steering, parking, reserve, battery or solar loads in this route-only study.',
        'Optimistic signed-work energy bound uses exact endpoint mgDeltaZ; smoothing need not conserve pointwise vertical work.',
        'No physical climbing, braking or system acceptance; roots/lateral stability/contact and rollback remain unresolved.',
    ])
    (output/'curves.json').write_text(json.dumps(data, allow_nan=False, separators=(',', ':'))+'\n')
    summaries = [dict(id=c['parameters']['id'], **{k:v for k,v in c['parameters'].items()
                  if k not in ('id','drive')}, **c['parameters']['drive'], **c['summary']) for c in cases]
    (output/'summary.json').write_text(json.dumps(summaries, indent=2)+'\n')
    with (output/'curves.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=cases[0]['curve'][0])
        writer.writeheader()
        for case in cases:
            writer.writerows(case['curve'])
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    fig = plt.figure(figsize=(12, 10))
    gs = fig.add_gridspec(2, 2, height_ratios=(1, 2))
    profile_ax = fig.add_subplot(gs[0, :])
    for key, label in [('slope_raw_rad','Raw 0.5m segments'),('slope_rad','Recorded 5m window')]:
        profile_ax.plot([r['s_m'] for r in route],
                        [100*math.tan(r[key]) for r in route],label=label)
    profile_ax.set(xlabel='Horizontal route chainage (m)', ylabel='Uphill grade (%)')
    profile_ax.legend(); profile_ax.grid(alpha=.25)
    labels = [f'μ={mu:g}, Crr={crr:g}, {grade}' for mu, crr, grade in
              itertools.product(FRICTIONS, ROLLING, GRADES)]
    for panel, (name, _) in enumerate(masses):
        ax = fig.add_subplot(gs[1, panel])
        matrix = np.array([[next(c['summary']['distance_m'] for c in cases
                    if c['parameters']['mass_profile']==name and c['parameters']['grade']==grade
                    and c['parameters']['drive']['friction']==mu
                    and c['parameters']['drive']['rolling_resistance']==crr
                    and c['parameters']['drive']['wheel_stall_torque_nm']==torque)
                    for torque in TORQUES] for mu, crr, grade in
                    itertools.product(FRICTIONS, ROLLING, GRADES)])
        artist = ax.imshow(matrix, aspect='auto', vmin=0, vmax=route[-1]['s_m'], cmap='viridis')
        ax.set_xticks(range(len(TORQUES)), [str(t) for t in TORQUES])
        ax.set_yticks(range(len(labels)), labels, fontsize=7)
        ax.set(xlabel='Assumed stall torque per wheel (N m)', title=name+' CAD mass + 0.6kg glider')
        fig.colorbar(artist, ax=ax, label='Chainage reached before first failure (m)')
    fig.suptitle('Afton route-energy sensitivity: uncalibrated model, no physical acceptance')
    fig.tight_layout();fig.savefig(output/'route-energy.svg');plt.close(fig)
    manifest = dict(experiment_id='afton-route-energy-036',
        executed_at=datetime.now(timezone.utc).isoformat(), source_commit=source,
        command='python -m experiments.afton_route_study --output '+str(output),
        runtime=dict(python=platform.python_version(), platform=platform.platform(),
                     matplotlib=matplotlib.__version__, numpy=np.__version__),
        inputs=inputs, outputs={p.name:sha(p.read_bytes()) for p in output.iterdir() if p.is_file()},
        case_count=len(cases), curve_rows=sum(len(c['curve']) for c in cases),
        scope='Route-only assumed torque/current/friction sensitivity; no electronics or hardware acceptance')
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return summaries


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args().output)
