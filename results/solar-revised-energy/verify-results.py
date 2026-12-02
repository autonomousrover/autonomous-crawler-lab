"""Read-only result audit, except for its own new verification.json report."""
from pathlib import Path
import csv
import gzip
import hashlib
import json
import math
import subprocess
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
manifest = json.loads((HERE/'manifest.json').read_text())
protocol = json.loads((HERE/'inputs.json').read_text())
summary = json.loads((HERE/'summary.json').read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
registration = manifest['registered_commit']
assert registration == '0968301dc845d7f25a7bc9d1ba5c6fefe4f0826c'
for name, expected in manifest['artifact_sha256'].items():
    assert sha(HERE/name) == expected, name
for group in ['input_sha256','source_sha256']:
    for name, expected in manifest[group].items():
        assert sha(ROOT/name) == expected, name
        assert (ROOT/name).read_bytes() == subprocess.check_output(
            ['git','show',registration+':'+name],cwd=ROOT), name
registry = json.loads(subprocess.check_output(['git','show',registration+':research/registry.json'],cwd=ROOT))
assert any(n['id'] == 'solar-revised-energy-026' for n in registry['nodes'])
assert summary['case_count'] == protocol['case_count_declared'] == len(summary['cases']) ==139
assert len({s['case']['id'] for s in summary['cases']}) ==139
assert {s['case']['id'] for s in summary['cases']} == {c['id'] for c in protocol['cases']}
previous = {x['case']['id']:x for x in json.loads((ROOT/'results/solar-energy/summary.json').read_text())['cases']}
rows_total=0
max_step_residual=0.
max_request_error=0.
lost_completions=[]
for s in summary['cases']:
    case=s['case']; old=previous[case['original_case_id']]
    if case['antenna_increment_w']==.066:
        expected=.066*(12 if case['controller']=='sleep' else 24)
        max_request_error=max(max_request_error,abs(s['requested_load_wh']-old['requested_load_wh']-expected))
        assert abs(s['requested_load_wh']-old['requested_load_wh']-expected)<1e-9
        assert abs(s['solar_raw_wh']-old['solar_raw_wh'])<1e-9
        if old['energy_available_for_full_schedule'] and not s['energy_available_for_full_schedule']:
            lost_completions.append(case['id'])
    with gzip.open(HERE/(case['id']+'.csv.gz'),'rt',newline='') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==2880
    b=s['initial_battery_wh']; cap=s['initial_cap_wh']; time=0
    unserved=[]
    for r in rows:
        r={k:float(v) for k,v in r.items()}
        assert all(math.isfinite(v) for v in r.values())
        dt=r['time_s']-time
        assert dt==protocol['dt_s']
        assert 0<=r['battery_wh']<=protocol['battery']['capacity_wh']
        assert 0<=r['cap_wh']<=protocol['reserve']['capacity_wh']
        assert abs(r['battery_soc']-r['battery_wh']/protocol['battery']['capacity_wh'])<1e-12
        assert abs(r['requested_load_w']*dt/3600-r['served_load_wh']-r['unserved_wh'])<1e-10
        residual=b+cap+r['solar_raw_w']*dt/3600-r['battery_wh']-r['cap_wh']-r['served_load_wh']-r['curtailed_wh']-r['loss_wh']
        max_step_residual=max(max_step_residual,abs(residual))
        assert abs(residual)<1e-10
        unserved.append(r['unserved_wh'])
        b,cap,time=r['battery_wh'],r['cap_wh'],r['time_s']
    assert time==protocol['duration_s']
    assert abs(b-s['final_battery_wh'])<1e-12
    assert abs(cap-s['final_cap_wh'])<1e-12
    assert abs(sum(unserved)-s['unserved_wh'])<1e-10
    assert s['energy_available_for_full_schedule']==(not any(x>1e-12 for x in unserved))
    assert abs(s['ledger_residual_wh'])<protocol['acceptance']['ledger_abs_wh']
    rows_total+=len(rows)
counts=[]
for delta in [.033,.066,.1]:
    cases=[s for s in summary['cases'] if s['case']['antenna_increment_w']==delta]
    complete=[s for s in cases if s['energy_available_for_full_schedule']]
    counts.append(dict(antenna_increment_w=delta,cases=len(cases),complete=len(complete),unmet_demand=len(cases)-len(complete),
        complete_nondepleting=sum(s['final_battery_wh']>=s['initial_battery_wh'] for s in complete)))
report=dict(audited_utc=datetime.now(timezone.utc).isoformat(),registration=registration,
    check='All assertions passed; no simulation was re-executed',source_manifest_sha256=sha(HERE/'manifest.json'),
    verification_source_sha256=sha(Path(__file__)),original_manifest_sha256=sha(ROOT/'results/solar-energy/manifest.json'),
    output_artifact_hashes_verified=len(manifest['artifact_sha256']),
    input_hashes_and_registered_bytes_verified=len(manifest['input_sha256']),
    source_hashes_and_registered_bytes_verified=len(manifest['source_sha256']),
    cases_verified=139,rows_verified=rows_total,storage_bounds_verified=True,
    max_per_step_ledger_residual_wh=max_step_residual,
    max_full_run_ledger_residual_wh=max(abs(s['ledger_residual_wh']) for s in summary['cases']),
    max_nominal_requested_energy_increment_error_wh=max_request_error,
    grouped_case_counts=counts,lost_nominal_completions=lost_completions,
    actual_execution_command='/private/tmp/crawler-execution-venv/bin/python experiments/solar_revision_energy.py --registered-commit '+registration+' --output results/solar-revised-energy',
    verification_command='/private/tmp/crawler-execution-venv/bin/python results/solar-revised-energy/verify-results.py')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
