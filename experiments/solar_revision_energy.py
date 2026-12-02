"""Revised antenna load sensitivity using the unchanged stage016 energy model."""
from __future__ import annotations

import argparse
import copy
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import shlex
import subprocess
import sys

try:
    from experiments import solar_energy as original
except ModuleNotFoundError:
    import solar_energy as original

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / 'configs/solar/revision-energy-protocol.json'
ORIGINAL_MODEL_SHA256 = 'f67cd70360736baf3147c28878e357533b3a97fde9b7a04e8b9bb43375916f39'


def simulate_case(protocol, case):
    """Apply GNSS-on load to a copy; coordinated night sleep stays off."""
    nominal = protocol['antenna_load_revision']['nominal_increment_w']
    increment = case.get('antenna_increment_w', nominal)
    if not math.isfinite(increment) or increment < 0:
        raise ValueError('Antenna increment must be finite and nonnegative')
    effective = copy.deepcopy(protocol)
    for name in ('day_controller_w', 'awake_day_controller_w', 'awake_night_controller_w'):
        effective['loads'][name] = protocol['loads'][name] - nominal + increment
    return original.simulate_case(effective, case)


def run(output_dir, registered_commit):
    """Verify frozen inputs before executing this new preregistered case set."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    tracked = ['experiments/solar_energy.py', 'tests/test_solar_energy.py',
               'configs/solar/energy-protocol.json', 'experiments/solar_revision_energy.py',
               'tests/test_solar_revision_energy.py', 'configs/solar/revision-energy-protocol.json']
    if len(registered_commit) != 40:
        raise ValueError('Full preregistration commit required')
    input_hashes = {}
    for name in tracked:
        frozen = subprocess.check_output(['git', 'show', f'{registered_commit}:{name}'], cwd=ROOT)
        current = (ROOT/name).read_bytes()
        if frozen != current:
            raise ValueError(f'Uncommitted change after preregistration: {name}')
        input_hashes[name] = hashlib.sha256(current).hexdigest()
    if input_hashes['experiments/solar_energy.py'] != ORIGINAL_MODEL_SHA256:
        raise ValueError('Stage016 model changed')
    protocol = json.loads(PROTOCOL.read_text())
    registry = json.loads(subprocess.check_output(
        ['git', 'show', f'{registered_commit}:research/registry.json'], cwd=ROOT))
    nodes = registry.get('experiments', registry.get('nodes', []))
    if not any(node.get('id') == protocol['experiment_id'] for node in nodes):
        raise ValueError('Experiment ID absent from preregistration commit')
    if len(protocol['cases']) != protocol['case_count_declared']:
        raise ValueError('Preregistered case count mismatch')
    if len({c['id'] for c in protocol['cases']}) != len(protocol['cases']):
        raise ValueError('Duplicate case ID')
    source_hashes = {}
    for source in protocol['frozen_sources']:
        raw = (ROOT/source['path']).read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if actual != source['sha256']:
            raise ValueError(f'Source hash changed: {source["path"]}')
        frozen = subprocess.check_output(['git', 'show', f'{registered_commit}:{source["path"]}'], cwd=ROOT)
        if frozen != raw:
            raise ValueError(f'Source not frozen at registration: {source["path"]}')
        source_hashes[source['path']] = actual
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError('Refusing to overwrite nonempty result directory')
    started = datetime.now(timezone.utc).isoformat()
    output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for case in protocol['cases']:
        result = simulate_case(protocol, case)
        if abs(result['summary']['ledger_residual_wh']) > protocol['acceptance']['ledger_abs_wh']:
            raise RuntimeError(f'Energy conservation failed: {case["id"]}')
        with gzip.open(output_dir/f'{case["id"]}.csv.gz', 'wt', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(result['trace'][0]))
            writer.writeheader(); writer.writerows(result['trace'])
        results.append(result)
    summaries = [r['summary'] for r in results]
    success = sum(s['energy_available_for_full_schedule'] for s in summaries)
    (output_dir/'summary.json').write_text(json.dumps(dict(
        experiment_id=protocol['experiment_id'], case_count=len(results), cases=summaries,
        successful_schedules=success, interpretation='Model energy availability only; antenna bias/current/gain unverified; loads uncoupled from mast mass and dynamics; no physical charging or autonomy claim'), indent=2)+'\n')
    (output_dir/'inputs.json').write_bytes(PROTOCOL.read_bytes())
    fig, ax = plt.subplots(2, 1, figsize=(12, 8), constrained_layout=True)
    for result in results:
        c = result['summary']['case']
        if c.get('showcase'):
            rows = result['trace']
            ax[0].plot([r['time_s']/3600 for r in rows], [r['battery_soc']*100 for r in rows], label=c['panel'])
            ax[1].plot([r['time_s']/3600 for r in rows], np.cumsum([r['unserved_wh'] for r in rows]), label=c['panel'])
    ax[0].set(ylabel='Battery SOC (%)', title='Revised antenna: nominal +0.066 W when GNSS on — uncalibrated model')
    ax[1].set(xlabel='Hours since synthetic midnight', ylabel='Cumulative unserved load (Wh)')
    for a in ax:
        a.grid(alpha=.25); a.legend()
    fig.savefig(output_dir/'energy-comparison.png', dpi=160); plt.close(fig)
    original.write_viewer(output_dir/'index.html', results)
    viewer = (output_dir/'index.html').read_text()
    viewer = viewer.replace('<h1>Solar energy and duty cycle</h1>', '<h1>Revised antenna energy sensitivity</h1>')
    viewer = viewer.replace('Recorded model results · uncalibrated loads · no physical charging',
        'Recorded revised-load model · 0.033/0.066/0.100 W antenna increments · uncalibrated motion loads · no physical charging')
    (output_dir/'index.html').write_text(viewer)
    artifacts = {str(p.relative_to(output_dir)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in sorted(output_dir.iterdir()) if p.is_file() and p.name != 'manifest.json'}
    manifest = dict(experiment_id=protocol['experiment_id'], started_utc=started,
        finished_utc=datetime.now(timezone.utc).isoformat(), registered_commit=registered_commit,
        head_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        tools=dict(python=sys.version,numpy=np.__version__,matplotlib=matplotlib.__version__,platform=original.platform.platform()),
        input_sha256=input_hashes, source_sha256=source_hashes, artifact_sha256=artifacts,
        command=shlex.join(sys.argv), cases_preregistered=len(results),
        model_reused_unchanged_sha256=ORIGINAL_MODEL_SHA256,
        capture_status='separate actual browser screenshot required; not generated by simulator')
    (output_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return dict(case_count=len(results), successful_schedules=success,
                max_ledger_residual_wh=max(abs(s['ledger_residual_wh']) for s in summaries))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'results/solar-revised-energy')
    parser.add_argument('--registered-commit', required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output,args.registered_commit),indent=2))
