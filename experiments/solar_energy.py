"""Finite solar/battery/reserve energy ledger. Assumptions, not calibrated hardware."""
from __future__ import annotations

import argparse
import copy
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import html
import json
import math
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / 'configs/solar/energy-protocol.json'


def energy_step(*, initial_wh, solar_raw_wh, load_wh, duration_h, capacity_wh,
                reserve_wh=0., pv_efficiency=1., load_efficiency=1.,
                charge_efficiency=1., discharge_efficiency=1., charge_limit_w=0.,
                charging_enabled=False):
    """Solar feeds load first. Store limits and all conversion losses are explicit."""
    values = (initial_wh, solar_raw_wh, load_wh, duration_h, capacity_wh,
              reserve_wh, charge_limit_w)
    if not all(math.isfinite(v) and v >= 0 for v in values):
        raise ValueError('Energy, time, capacity and limits must be finite and nonnegative')
    efficiencies = (pv_efficiency, load_efficiency, charge_efficiency, discharge_efficiency)
    if not all(0 < v <= 1 for v in efficiencies):
        raise ValueError('Efficiencies must be in (0, 1]')
    if initial_wh > capacity_wh or reserve_wh > capacity_wh:
        raise ValueError('Initial/reserve energy exceeds capacity')
    pv_bus = solar_raw_wh * pv_efficiency
    bus_demand = load_wh / load_efficiency
    direct = min(pv_bus, bus_demand)
    shortfall = bus_demand - direct
    removed = min(max(0., initial_wh-reserve_wh), shortfall/discharge_efficiency)
    served_bus = direct + removed*discharge_efficiency
    served = served_bus*load_efficiency
    energy = initial_wh - removed
    excess = pv_bus-direct
    charge = 0.
    if charging_enabled:
        charge = min(excess, charge_limit_w*duration_h,
                     max(0., capacity_wh-energy)/charge_efficiency)
    energy += charge*charge_efficiency
    curtailed = max(0., excess-charge)
    loss = (solar_raw_wh-pv_bus + served_bus-served +
            removed*(1-discharge_efficiency) + charge*(1-charge_efficiency))
    return dict(final_wh=energy, served_wh=served, unserved_wh=max(0., load_wh-served),
                curtailed_wh=curtailed, loss_wh=loss, discharged_wh=removed,
                charge_bus_wh=charge)


def periodic_overlap(start_s, end_s, period_s, offset_s, active_s):
    """Exact overlap with a repeated pulse, including pulses shorter than a timestep."""
    if period_s <= 0 or not 0 <= active_s <= period_s or end_s < start_s:
        raise ValueError('Invalid periodic interval')
    def primitive(t):
        cycles = math.floor((t-offset_s)/period_s)
        phase = t-offset_s-cycles*period_s
        return cycles*active_s + min(phase, active_s)
    return primitive(end_s)-primitive(start_s)


def synthetic_protocol():
    """Small synthetic unit fixture; never a registered mission case."""
    return dict(duration_s=120, dt_s=10, daylight_h=[0, 24], irradiance_peak_w_m2=1000,
                panel_expected_stc_w={'fixture': 10}, battery=dict(capacity_wh=5.55,
                initial_soc=.8, reserve_soc=.2, charge_efficiency=.9,
                discharge_efficiency=.92, charge_voltage_assumed_v=8.4),
                conversion=dict(pv_to_bus=.85, load_bus_to_output=.85,
                cap_bus_to_storage=.85), reserve=dict(capacity_wh=20*25/7200,
                initial_wh=0, leakage_w=.004, charge_bus_limit_w=1.25,
                minimum_battery_soc_for_recharge=.3),
                loads=dict(day_controller_w=.25, sleep_controller_w=.03,
                awake_night_controller_w=.85, awake_day_controller_w=.85,
                drive_motion_w=6, drive_idle_w=.03, drive_period_s=600,
                pi_boot_w=6, pi_boot_s=30, pi_run_w=4, pi_run_s=90,
                pi_shutdown_w=3, pi_shutdown_s=10, pi_period_s=900,
                pi_off_w=.005, solar_supervisor_w=.005),
                cases=[dict(id='synthetic-fixture', panel='fixture', sun_scale=1.,
                orientation_factor=1., temperature_factor=1., controller='sleep',
                motion_duty=.02, pi='off', charge_limit_a=.15,
                charging_enabled=True, temperature_charge_allowed=True)])


def simulate_case(protocol, case):
    """Integrate one declared synthetic schedule, retaining unmet demand after depletion."""
    b, conv, reserve, loads = (protocol[k] for k in ('battery', 'conversion', 'reserve', 'loads'))
    energy = b['capacity_wh']*b['initial_soc']
    initial_battery = energy
    cap = reserve['initial_wh']
    initial_cap = cap
    totals = dict(solar_raw_wh=0., served_load_wh=0., requested_load_wh=0.,
                  unserved_wh=0., curtailed_wh=0., loss_wh=0., cap_charged_wh=0.,
                  cap_leakage_wh=0., battery_charged_bus_wh=0.)
    trace = []
    first_unserved = None
    sunrise, sunset = protocol['daylight_h']
    for start in range(0, protocol['duration_s'], protocol['dt_s']):
        end = min(start+protocol['dt_s'], protocol['duration_s'])
        seconds = end-start
        hours = seconds/3600
        clock = ((start+end)/7200) % 24
        daylight = sunrise <= clock < sunset
        irradiance = (protocol['irradiance_peak_w_m2']*case['sun_scale']*
                      max(0., math.sin(math.pi*(clock-sunrise)/(sunset-sunrise)))) if daylight else 0.
        solar_w = (protocol['panel_expected_stc_w'][case['panel']] * irradiance/1000 *
                   case['orientation_factor']*case['temperature_factor'])
        controller_w = (loads['day_controller_w'] if case['controller']=='sleep' else
                        loads['awake_day_controller_w']) if daylight else (
                        loads['sleep_controller_w'] if case['controller']=='sleep' else
                        loads['awake_night_controller_w'])
        moving_s = periodic_overlap(start, end, loads['drive_period_s'], 0,
                                   case['motion_duty']*loads['drive_period_s']) if daylight else 0.
        drive_w = ((case.get('drive_motion_w_override', loads['drive_motion_w'])*moving_s + loads['drive_idle_w']*(seconds-moving_s))/seconds
                   if daylight else 0.)
        pi_w = loads['pi_off_w']
        if daylight and case['pi']=='periodic':
            pi_j = 0.
            offset = 0.
            for state in ('boot', 'run', 'shutdown'):
                duration = loads[f'pi_{state}_s']
                overlap = periodic_overlap(start, end, loads['pi_period_s'], offset, duration)
                pi_j += (loads[f'pi_{state}_w']-loads['pi_off_w'])*overlap
                offset += duration
            pi_w += pi_j/seconds
        main_w = controller_w+drive_w+pi_w+loads['solar_supervisor_w']
        leaked = min(cap, reserve['leakage_w']*hours)
        cap -= leaked
        common = dict(duration_h=hours, capacity_wh=b['capacity_wh'],
                      reserve_wh=b['reserve_soc']*b['capacity_wh'],
                      charge_efficiency=b['charge_efficiency'],
                      discharge_efficiency=b['discharge_efficiency'])
        main = energy_step(initial_wh=energy, solar_raw_wh=solar_w*hours,
                           load_wh=main_w*hours, pv_efficiency=conv['pv_to_bus'],
                           load_efficiency=conv['load_bus_to_output'],
                           charging_enabled=False, charge_limit_w=0, **common)
        cap_request = min(max(0., reserve['capacity_wh']-cap),
                          reserve['charge_bus_limit_w']*hours*conv['cap_bus_to_storage'])
        # Main load has priority. Only recharge cap from battery above a separate gate;
        # residual solar can still recharge it when that battery gate is not met.
        cap_reserve = max(common['reserve_wh'],
                          min(main['final_wh'], b['capacity_wh']*reserve['minimum_battery_soc_for_recharge']))
        common['reserve_wh'] = cap_reserve
        backup = energy_step(initial_wh=main['final_wh'], solar_raw_wh=main['curtailed_wh'],
                             load_wh=cap_request, pv_efficiency=1.,
                             load_efficiency=conv['cap_bus_to_storage'],
                             charge_limit_w=case['charge_limit_a']*b['charge_voltage_assumed_v'],
                             charging_enabled=(case['charging_enabled'] and
                                               case['temperature_charge_allowed']), **common)
        cap += backup['served_wh']
        energy = backup['final_wh']
        totals['solar_raw_wh'] += solar_w*hours
        totals['served_load_wh'] += main['served_wh']
        totals['requested_load_wh'] += main_w*hours
        totals['unserved_wh'] += main['unserved_wh']
        totals['curtailed_wh'] += backup['curtailed_wh']
        totals['loss_wh'] += main['loss_wh']+backup['loss_wh']+leaked
        totals['cap_charged_wh'] += backup['served_wh']
        totals['cap_leakage_wh'] += leaked
        totals['battery_charged_bus_wh'] += backup['charge_bus_wh']
        if main['unserved_wh'] > 1e-12 and first_unserved is None:
            first_unserved = start/3600
        trace.append(dict(time_s=end, irradiance_w_m2=irradiance, solar_raw_w=solar_w,
                          requested_load_w=main_w, controller_w=controller_w, drive_w=drive_w,
                          pi_w=pi_w, battery_wh=energy, battery_soc=energy/b['capacity_wh'],
                          cap_wh=cap, cap_charge_output_wh=backup['served_wh'],
                          served_load_wh=main['served_wh'], unserved_wh=main['unserved_wh'],
                          battery_charge_bus_wh=backup['charge_bus_wh'],
                          curtailed_wh=backup['curtailed_wh'],
                          loss_wh=main['loss_wh']+backup['loss_wh']+leaked))
    residual = initial_battery+initial_cap+totals['solar_raw_wh']-(
        energy+cap+totals['served_load_wh']+totals['curtailed_wh']+totals['loss_wh'])
    summary = dict(case=case, **totals, initial_battery_wh=initial_battery,
                   final_battery_wh=energy, initial_cap_wh=initial_cap, final_cap_wh=cap,
                   ledger_residual_wh=residual, first_unserved_h=first_unserved,
                   energy_available_for_full_schedule=(first_unserved is None),
                   hardware_validated=False)
    return dict(summary=summary, trace=trace)


def write_viewer(path, results):
    """Offline viewer of recorded data, not a browser re-execution of physics."""
    data = []
    for result in results:
        rows = result['trace']
        display = rows[::10]
        if display[-1] is not rows[-1]:
            display = display+[rows[-1]]
        data.append(dict(summary=result['summary'], rows=[[x[k] for k in (
            'time_s','battery_soc','solar_raw_w','requested_load_w','cap_wh')]
            for x in display]))
    payload = json.dumps(data, separators=(',', ':')).replace('</', '<\\/')
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Solar energy traces</title><style>
body{font:16px system-ui;background:#10171c;color:#edf4f5;margin:0;padding:28px;max-width:1150px}h1{font-size:30px}p{line-height:1.5;color:#bfccd0}select{max-width:100%;padding:10px;background:#20313b;color:white;border:1px solid #45606b}canvas{width:100%;height:350px;background:#16242c;margin-top:20px;border-radius:6px}pre{white-space:pre-wrap;background:#16242c;padding:16px;font-size:14px}label{display:block;margin:20px 0 8px}.badge{color:#ffcf7c}</style>
<h1>Solar energy and duty cycle</h1><p class="badge">Recorded model results · uncalibrated loads · no physical charging</p><p>24-hour schedules use manufacturer expected STC panel power and synthetic sun/shade. Unserved demand remains visible. The battery has finite capacity; the separate reserve bank consumes energy to charge. Viewer shows every tenth recorded point (5 minutes); compressed CSVs preserve 30-second integration.</p><label for="case">Preregistered case</label><select id="case"></select><canvas id="soc" width="1100" height="350" aria-label="Battery state of charge and reserve energy chart"></canvas><canvas id="power" width="1100" height="350" aria-label="Solar and requested power chart"></canvas><pre id="detail"></pre>
<script>const data=PAYLOAD,select=document.getElementById('case');data.forEach((r,i)=>{let o=document.createElement('option');o.value=i;o.textContent=r.summary.case.id;select.append(o)});
function chart(id,rows,series,max,title){let c=document.getElementById(id),g=c.getContext('2d'),w=c.width,h=c.height;g.clearRect(0,0,w,h);g.font='16px system-ui';g.fillStyle='#d8e3e6';g.fillText(title,55,27);g.strokeStyle='#354852';g.lineWidth=1;for(let j=0;j<=4;j++){let y=60+(h-110)*j/4;g.beginPath();g.moveTo(55,y);g.lineTo(w-25,y);g.stroke();g.fillText((max*(1-j/4)).toFixed(1),8,y+5)}for(let j=0;j<=6;j++)g.fillText(j*4+'h',55+(w-80)*j/6,h-18);series.forEach((s,k)=>{g.strokeStyle=s.color;g.lineWidth=2;g.beginPath();rows.forEach((r,i)=>{let x=55+(w-80)*r[0]/86400,y=h-50-(h-110)*r[s.col]*s.scale/max;i?g.lineTo(x,y):g.moveTo(x,y)});g.stroke();g.fillStyle=s.color;g.fillText(s.name,180+k*270,27)});}
function render(){let r=data[+select.value],s=r.summary;chart('soc',r.rows,[{col:1,scale:100,color:'#75d6bd',name:'Battery SOC %'},{col:4,scale:1000,color:'#f2bd66',name:'Reserve energy mWh'}],100,'Stored energy');let max=Math.max(2,...r.rows.map(x=>Math.max(x[2],x[3])))*1.1;chart('power',r.rows,[{col:2,scale:1,color:'#eccc73',name:'Raw solar W'},{col:3,scale:1,color:'#f69288',name:'Requested load W'}],max,'Power');document.getElementById('detail').textContent=JSON.stringify({first_unserved_h:s.first_unserved_h,full_schedule_energy_available:s.energy_available_for_full_schedule,solar_raw_Wh:s.solar_raw_wh,requested_load_Wh:s.requested_load_wh,unserved_Wh:s.unserved_wh,final_battery_Wh:s.final_battery_wh,final_cap_Wh:s.final_cap_wh,conversion_and_leak_losses_Wh:s.loss_wh,curtailed_Wh:s.curtailed_wh,ledger_residual_Wh:s.ledger_residual_wh,case:s.case},null,2)}select.onchange=render;render();</script></html>'''
    path.write_text(page.replace('PAYLOAD', payload))


def run(output_dir, registered_commit):
    """Execute only after the owner has committed this protocol and implementation."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    tracked = ['experiments/solar_energy.py','tests/test_solar_energy.py',
               'configs/solar/energy-protocol.json']
    if len(registered_commit)!=40:
        raise ValueError('Full preregistration commit required')
    input_hashes = {}
    for name in tracked:
        frozen = subprocess.check_output(['git','show',f'{registered_commit}:{name}'], cwd=ROOT)
        current = (ROOT/name).read_bytes()
        if frozen != current:
            raise ValueError(f'Uncommitted change after preregistration: {name}')
        input_hashes[name] = hashlib.sha256(current).hexdigest()
    protocol = json.loads(PROTOCOL.read_text())
    # The registry is owned by the integration agent; verify registration exists at that commit.
    registry = subprocess.check_output(['git','show',f'{registered_commit}:research/registry.json'], cwd=ROOT)
    if protocol['experiment_id'].encode() not in registry:
        raise ValueError('Experiment ID absent from preregistration commit')
    source_hashes = {}
    for source in protocol['frozen_sources']:
        raw = (ROOT/source['path']).read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if actual != source['sha256']:
            raise ValueError(f'Source hash changed: {source["path"]}')
        source_hashes[source['path']] = actual
    started = datetime.now(timezone.utc).isoformat()
    output_dir = Path(output_dir)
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
    summaries = [x['summary'] for x in results]
    (output_dir/'summary.json').write_text(json.dumps(dict(
        experiment_id=protocol['experiment_id'],case_count=len(results),cases=summaries,
        successful_schedules=sum(x['energy_available_for_full_schedule'] for x in summaries),
        interpretation='Model energy availability only; no physical charging, autonomy or electrical safety claim'),indent=2)+'\n')
    (output_dir/'inputs.json').write_bytes(PROTOCOL.read_bytes())
    fig, ax = plt.subplots(2,1,figsize=(12,8),constrained_layout=True)
    for panel in ('none','P126','P105'):
        selected = [x for x in results if x['summary']['case'].get('showcase') and
                    x['summary']['case']['panel']==panel]
        for result in selected:
            rows=result['trace'];ax[0].plot([x['time_s']/3600 for x in rows],
                [x['battery_soc']*100 for x in rows],label=panel)
            ax[1].plot([x['time_s']/3600 for x in rows],
                np.cumsum([x['unserved_wh'] for x in rows]),label=panel)
    ax[0].set(ylabel='Battery SOC (%)',title='Recorded 24-hour energy schedules — uncalibrated model')
    ax[1].set(xlabel='Hours since synthetic midnight',ylabel='Cumulative unserved load (Wh)')
    for a in ax:a.grid(alpha=.25);a.legend()
    fig.savefig(output_dir/'energy-comparison.png',dpi=160);plt.close(fig)
    write_viewer(output_dir/'index.html',results)
    artifacts = {str(p.relative_to(output_dir)):hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in sorted(output_dir.iterdir()) if p.is_file() and p.name!='manifest.json'}
    manifest = dict(experiment_id=protocol['experiment_id'],started_utc=started,
        finished_utc=datetime.now(timezone.utc).isoformat(),registered_commit=registered_commit,
        head_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        tools=dict(python=sys.version,numpy=np.__version__,matplotlib=matplotlib.__version__,
                   platform=platform.platform()),input_sha256=input_hashes,
        source_sha256=source_hashes,artifact_sha256=artifacts,
        command=' '.join(sys.argv),cases_preregistered=len(results),
        capture_status='separate actual browser screenshot required; not generated by simulator')
    (output_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return dict(case_count=len(results),successful_schedules=sum(x['energy_available_for_full_schedule'] for x in summaries),
                max_ledger_residual_wh=max(abs(x['ledger_residual_wh']) for x in summaries))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'results/solar-energy')
    parser.add_argument('--registered-commit',required=True)
    args=parser.parse_args()
    print(json.dumps(run(args.output,args.registered_commit),indent=2))
