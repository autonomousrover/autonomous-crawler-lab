"""Plot recorded sourcing and native-audit evidence; no vehicle simulation."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import sys
import subprocess
from datetime import datetime, timezone

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from experiments.interconnect_economics import procurement_order

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = 'https://github.com/pwdel/autonomous-crawler-lab'
EVIDENCE = '35f8ce6a70b7d1eaeef00d616c2e514f55963162'
INPUTS = [
    'configs/interconnect/market.json',
    'research/sources/interconnect-2026-12-04/manufacturer-connector-masses.json',
] + [f'results/interconnect-schematic/run-09/{v}/{name}'
     for v in ('harness', 'carrier')
     for name in ('pin-net-equivalence.json', 'erc-disposition.json', 'interface-schedule.csv',
                  'mating-schedule.csv', 'wire-cut-list.csv')]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit('Use a new output directory; previous evidence is retained.')
    producer = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT).strip():
        raise SystemExit('Commit source before producing evidence figures.')
    blobs = {p: subprocess.check_output(['git', 'show', f'{EVIDENCE}:{p}'], cwd=ROOT) for p in INPUTS}
    market = json.loads(blobs[INPUTS[0]])
    masses = {p['mpn']: p['mass_g'] for p in json.loads(blobs[INPUTS[1]])['items']}
    populations = {
        'Wire-to-wire': {'0430250400': 1, '0430200400': 1, '0430300007': 4, '0430310007': 4},
        'PCB mating set': {'0430250400': 1, '0430450400': 1, '0430300007': 4},
    }
    sourcing = {}
    for label, parts in populations.items():
        sourcing[label] = {
            'installed_hardware_mass_g': sum(masses[k]*n for k, n in parts.items()),
            'procurement': {str(units): procurement_order({k: n*units for k, n in parts.items()}, market)
                            for units in (1, 5)},
        }
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.hashsalt': 'rover-interconnect-evidence-v1'})
    colors = ['#236b85', '#ba702d']
    fig, axes = plt.subplots(1, 3, figsize=(12.8, 4.7))
    for ax, units in zip(axes[:2], (1, 5)):
        values = [sourcing[k]['procurement'][str(units)]['material_cost_usd'] for k in populations]
        bars = ax.bar(list(populations), values, color=colors, width=.6)
        ax.bar_label(bars, labels=[f'${v:.2f}' for v in values], padding=4)
        ax.set_ylim(0, max(values)*1.25)
        ax.set_ylabel('Combined hardware order (USD)')
        ax.set_title(f"{units} four-position " + ('boundaries' if units != 1 else 'boundary'))
    values = [sourcing[k]['installed_hardware_mass_g'] for k in populations]
    bars = axes[2].bar(list(populations), values, color=colors, width=.6)
    axes[2].bar_label(bars, labels=[f'{v:.3f} g' for v in values], padding=4)
    axes[2].set_ylim(0, max(values)*1.25)
    axes[2].set_ylabel('Manufacturer mating-hardware mass (g)')
    axes[2].set_title('One installed mating set')
    fig.suptitle('Four-position sourcing example — mating hardware only', weight='bold')
    fig.text(.025, .035, 'PCB, wire, strain relief, tools, labor and delivered charges excluded.\n'
             'Dated offers: 4 Dec 2026. A low bare-board price alone does not decide whole-rover cost or mass.', fontsize=9)
    fig.tight_layout(rect=(0, .13, 1, .94))
    args.out.mkdir(parents=True)
    fig.savefig(args.out/'sourcing-043.svg', metadata={'Date': None})
    fig.savefig(args.out/'sourcing-043.png', dpi=160)
    plt.close(fig)

    audit = {}
    for variant in ('harness', 'carrier'):
        prefix = f'results/interconnect-schematic/run-09/{variant}/'
        equiv = json.loads(blobs[prefix+'pin-net-equivalence.json'])
        erc = json.loads(blobs[prefix+'erc-disposition.json'])
        rows = lambda name: list(csv.DictReader(blobs[prefix+name].decode().splitlines()))
        audit[variant] = {**equiv, 'reviewed_erc': len(erc['reviewed']),
                          'unexplained_erc': len(erc['unexplained']),
                          'functional_paths': len(rows('interface-schedule.csv')),
                          'mates': len(rows('mating-schedule.csv')),
                          'cuts': len(rows('wire-cut-list.csv'))}
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.5))
    x = np.arange(2)
    axes[0, 0].bar(x-.18, [audit[v]['expected_references'] for v in audit], .36,
                   label='Canonical', color=colors[0])
    axes[0, 0].bar(x+.18, [audit[v]['native_references'] for v in audit], .36,
                   label='Native', color=colors[1])
    axes[0, 0].set_xticks(x, list(audit)); axes[0, 0].set_ylabel('References'); axes[0, 0].legend()
    axes[0, 0].set_title('Exact native population')
    axes[0, 1].bar(x, [audit[v]['connected_pins'] for v in audit], label='Connected pins', color=colors[0])
    axes[0, 1].bar(x, [audit[v]['intentional_nc_pins'] for v in audit],
                   bottom=[audit[v]['connected_pins'] for v in audit], label='Explicit NCs', color=colors[1])
    axes[0, 1].set_xticks(x, list(audit)); axes[0, 1].set_ylabel('Pins'); axes[0, 1].legend()
    axes[0, 1].set_title('Connected and deliberate open pins')
    for i, key in enumerate(('functional_paths', 'mates', 'cuts')):
        axes[1, 0].bar(x+(i-1)*.25, [audit[v][key] for v in audit], .25,
                       label=key.replace('_', ' '))
    axes[1, 0].set_xticks(x, list(audit)); axes[1, 0].set_ylabel('Schedule rows'); axes[1, 0].legend()
    axes[1, 0].set_title('Endpoint-specific schedules')
    for i, key in enumerate(('reviewed_erc', 'unexplained_erc')):
        bars=axes[1, 1].bar(x+(i-.5)*.35, [audit[v][key] for v in audit], .35,
                            label=key.replace('_', ' '), color=colors[i])
        axes[1, 1].bar_label(bars, padding=3)
    axes[1, 1].set_xticks(x, list(audit)); axes[1, 1].set_ylabel('ERC findings')
    axes[1, 1].set_ylim(0, 4.5); axes[1, 1].legend(); axes[1, 1].set_title('Raw ERC exit 5 in each variant')
    fig.suptitle('Run 09 native/export audit — desktop candidate only', weight='bold')
    fig.text(.025, .025, 'Three specific source-reviewed ERC dispositions per variant; no unexplained findings.\n'
             'Representation and schedule checks do not establish physical power, charging, motion or safety capability.', fontsize=9)
    fig.tight_layout(rect=(0, .09, 1, .95))
    fig.savefig(args.out/'schematic-044.svg', metadata={'Date': None})
    fig.savefig(args.out/'schematic-044.png', dpi=160)
    plt.close(fig)
    (args.out/'figure-data.json').write_text(json.dumps({'sourcing': sourcing, 'native_audit': audit}, indent=2)+'\n')
    outputs = {p.name: sha(p.read_bytes()) for p in sorted(args.out.iterdir())}
    manifest = {
        'kind': 'recorded-evidence-figure-derivative', 'producing_commit': producer,
        'created_at': datetime.now(timezone.utc).isoformat(),
        'software': {'python': platform.python_version(), 'matplotlib': matplotlib.__version__, 'numpy': np.__version__},
        'inputs': [{'repository': REPOSITORY, 'commit': EVIDENCE, 'path': p, 'sha256': sha(data)}
                   for p, data in blobs.items()],
        'source_files': [{'commit': producer, 'path': p, 'sha256': sha(subprocess.check_output(['git', 'show', f'{producer}:{p}'], cwd=ROOT))} for p in ['experiments/interconnect_evidence_figures.py', 'experiments/interconnect_economics.py', 'experiments/interconnect_data.py']],
        'command': [sys.executable, '-m', 'experiments.interconnect_evidence_figures', '--out', str(args.out)],
        'outputs': outputs,
        'limits': 'No new vehicle or electrical simulation; dated observations and existing native results only. Figures are not screenshots.',
    }
    (args.out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')


if __name__ == '__main__':
    main()
