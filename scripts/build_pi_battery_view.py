#!/usr/bin/env python3
"""Create a bounded display derivative of immutable C041 and 042 mission evidence.

No model runs, interpolation, rounding, summary recalculation or source edits.
Raw downloads point to the explicitly supplied source commit, which must already
contain both completed studies. A later commit can pin this display derivative.
"""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import re
import subprocess

REPOSITORY = 'https://github.com/pwdel/autonomous-crawler-lab'
RAW = 'https://raw.githubusercontent.com/pwdel/autonomous-crawler-lab/'
STUDIES = [('pi-battery-mission-041', 'results/pi-wake-battery/'),
           ('pi-service-priority-042', 'results/pi-service-priority/')]
BATTERY_FIELDS = ('id', 'manufacturer', 'part_number', 'nominal_wh', 'usable_wh',
                  'mass_g', 'total_mass_kg', 'product_url', 'configuration',
                  'pack_mass_class', 'modeled_mass_range_g', 'pack_dimensions_lwh_mm')


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def read_blob(lab, commit, name):
    return subprocess.check_output(['git', '-C', str(lab), 'show', commit + ':' + name], stderr=subprocess.PIPE)


def sample(rows, maximum):
    if len(rows) <= maximum:
        return rows
    indices = sorted({round(i * (len(rows) - 1) / (maximum - 1)) for i in range(maximum)})
    return [rows[index] for index in indices]


def build(lab, source_commit, output, max_trace=120, max_bytes=3_000_000):
    if not re.fullmatch(r'[0-9a-fA-F]{40}', source_commit):
        raise ValueError('--source-source requires a full immutable 40-character commit')
    if max_trace < 2 or max_trace > 120:
        raise ValueError('Trace sample maximum must be 2–120')
    lab = Path(lab).resolve()
    commit = subprocess.check_output(['git', '-C', str(lab), 'rev-parse', source_commit + '^{commit}']).decode().strip()
    loaded, source_records, studies = [], [], []
    for ident, directory in STUDIES:
        name = directory + 'viewer-data.json'
        raw = read_blob(lab, commit, name)
        packet = json.loads(raw)
        if not packet.get('cases'):
            raise ValueError('Required completed study has no cases: ' + ident)
        source_records.append(dict(study=ident, source_path=name, source_sha256=sha256(raw), bytes=len(raw),
                                   viewer_data_url=RAW + commit + '/' + name,
                                   manifest_url=RAW + commit + '/' + directory + 'manifest.json',
                                   comparison_url=RAW + commit + '/' + directory + 'comparison.csv'))
        studies.append(dict(id=ident, source=RAW + commit + '/' + name,
                            service_requirements=packet.get('service_requirements', {})))
        loaded.append((ident, directory, packet))
    policy_snapshot = json.loads(read_blob(lab, commit, 'results/pi-wake-control/triggers-and-polls.json'))['policy']
    base = loaded[0][2]
    raw_catalog = RAW + commit + '/configs/pi-wake-battery/packs.json'
    metadata = dict(scope='Compact recorded display derivative of C041 and 042; uncalibrated simulations, no hardware acceptance.',
                    assumptions=list(dict.fromkeys(str(value) for _, _, packet in loaded for value in packet.get('assumptions', []))),
                    service_requirements=base.get('service_requirements', {}), studies=studies,
                    batteries=[{key: pack[key] for key in BATTERY_FIELDS if key in pack} | {'raw_catalog_url': raw_catalog}
                               for pack in base.get('batteries', [])],
                    policy_faults=base.get('policy_faults', []), battery_screen=base.get('battery_screen', []),
                    raw_source_repository=REPOSITORY, raw_source_commit=commit, raw_sources=source_records,
                    raw_catalog_url=raw_catalog)
    sample_max = max_trace
    while True:
        cases, ids = [], set()
        for ident, directory, packet in loaded:
            for original in packet['cases']:
                if original['id'] in ids:
                    raise ValueError('Case ID collision across source studies: ' + original['id'])
                ids.add(original['id'])
                case = {key: value for key, value in original.items()
                        if key not in ('parameters', 'trace', 'events', 'tasks', 'steps') and (key == 'summary' or not isinstance(value, (list, dict)))}
                # Only captured control inputs: explanation does not rerun a model.
                controls = ('restart_soc','stop_soc','task_interval_s','task_deadline_s','boot_s','work_s','shutdown_s','cooldown_s','control_reserve_h','forecast_h','forecast_min_wh','pi_boot_rail_w','pi_run_rail_w','pi_shutdown_rail_w','compute_efficiency','aon_efficiency','controller_awake_rail_w','carrier_active_rail_w','esc_idle_bus_w','switch_loss_wh','admission_margin','eta_discharge')
                case['policy_parameters'] = {key: original['parameters'][key] for key in controls}
                case['policy_parameters'].update(boot_timeout_s=policy_snapshot['boot_timeout_s'],shutdown_timeout_s=policy_snapshot['shutdown_timeout_s'])
                original_trace = original.get('trace', [])
                original_events = original.get('events', [])
                case.update(source_study=ident, raw_base=RAW + commit + '/' + directory,
                            trace=sample(original_trace, sample_max),
                            events=original_events if len(original_events) <= 50 else original_events[:30] + original_events[-20:],
                            display_sampling=dict(original_trace_samples=len(original_trace), display_trace_samples=min(sample_max, len(original_trace)),
                                                  original_events=len(original_events), display_events=min(50, len(original_events)),
                                                  trace_method='Evenly spaced original sample indices, including first and last; no interpolation or rounding.',
                                                  event_method='All when at most 50; otherwise first 30 and last 20 original events. Exact full log linked separately.'))
                cases.append(case)
        data = metadata | dict(cases=cases, display_derivative=dict(schema_version=1, source_commit=commit,
            producer='scripts/build_pi_battery_view.py', producer_python=platform.python_version(), producer_sha256=sha256(Path(__file__).read_bytes()),
            trace_limit=sample_max, event_limit=50,
            method='Display-only thinning of original records. Scalar case fields and complete summary objects are preserved exactly; producing parameters remain in immutable source inputs. Both completed studies are required. No simulation, integration or new observations.',
            original_sources=source_records))
        raw = (json.dumps(data, separators=(',', ':'), allow_nan=False) + '\n').encode()
        if len(raw) <= max_bytes:
            break
        if sample_max <= 2:
            raise ValueError(f'Even a two-sample display exceeds the {max_bytes}-byte publication budget')
        sample_max = max(2, min(sample_max - 1, int(sample_max * max_bytes / len(raw) * .9)))
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return dict(source_commit=commit, cases=len(cases), trace_limit=sample_max,
                bytes=len(raw), sha256=sha256(raw), output=str(output))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lab', type=Path, required=True)
    parser.add_argument('--source-source', required=True, help='Full commit containing both completed model/result datasets')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--max-trace', type=int, default=120)
    parser.add_argument('--max-bytes', type=int, default=3_000_000)
    args = parser.parse_args()
    print(json.dumps(build(args.lab, args.source_source, args.output, args.max_trace, args.max_bytes), indent=2))


if __name__ == '__main__':
    main()
