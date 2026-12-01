"""Replay actual modeled motor-energy traces through the battery/compute model."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from experiments.energy_compute import config, integrate_battery, pi_profile, panel_power

ROOT=Path(__file__).resolve().parents[1]


def replay_power(file):
    """1s interval-average W from cumulative Joules, conserving trace energy."""
    rows=list(csv.DictReader(Path(file).open()))
    times=np.array([float(r['t_s']) for r in rows]);energy=np.array([float(r['input_energy_j']) for r in rows])
    edges=np.arange(0,times[-1]+1,1.)
    return np.diff(np.interp(edges,times,energy))


def run(output_dir:Path):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    output_dir.mkdir(parents=True,exist_ok=True)
    traces={n:ROOT/'results/drive_navigation'/f'{n}.csv' for n in ('flat','grade15','grade30')}
    powers={n:replay_power(p) for n,p in traces.items()}
    inputs=config();times=np.arange(14400);dt=10
    mild=np.concatenate([np.tile(powers['flat'],10),np.tile(powers['grade15'],5),np.zeros(40)])
    hills=np.concatenate([np.tile(powers['flat'],5),np.tile(powers['grade30'],10),np.zeros(40)])
    scenarios=[];all_traces={}
    for profile,cycle in [('mild',mild),('hills',hills)]:
        drive=np.resize(cycle,len(times))
        for duty in (0.,.1,1.):
            pi=pi_profile(times,duty,900)
            load=drive+.85+.4+pi
            for panel in (0.,5.):
                solar=np.full(len(times),float(panel_power(panel,600.,45.))*.9)
                # Ten-second bus interval averages conserve aggregate source/load energy.
                ledger=integrate_battery(load.reshape(-1,dt).mean(axis=1),solar.reshape(-1,dt).mean(axis=1),dt,5.55,5.55*.9,5.55*.2,.9,.92,1.5)
                source_wh=float(np.sum(solar)/3600);served=sum(r['served_wh'] for r in ledger)
                losses=sum(r['loss_wh'] for r in ledger);curtailed=sum(r['curtailed_wh'] for r in ledger)
                balance=5.55*.9+source_wh-ledger[-1]['energy_wh']-served-losses-curtailed
                first=next((r['time_s'] for r in ledger if r['unserved_wh']>1e-9),None)
                name=f'{profile}_pi_{duty}_panel_{panel}'
                scenarios.append(dict(name=name,profile=profile,pi_useful_duty=duty,panel_w=panel,
                    mean_motor_w=float(np.mean(drive)),mean_total_load_w=float(np.mean(load)),
                    first_unserved_s=first,balance_error_wh=balance,unserved_wh=sum(r['unserved_wh'] for r in ledger)))
                with (output_dir/(name+'.csv')).open('w') as f:
                    w=csv.DictWriter(f,fieldnames=list(ledger[0]),lineterminator='\n');w.writeheader();w.writerows(ledger)
                all_traces[name]=ledger
    summary=dict(trace_sha256={n:hashlib.sha256(p.read_bytes()).hexdigest() for n,p in traces.items()},
                 boundary='DC motor input-energy replay + independent compute/PV model, not closed-loop co-simulation',
                 assumptions=dict(capacity_wh=5.55,primary_w=.85,other_w=.4,irradiance_w_m2=600,cell_c=45,panel_bus_efficiency=.9,dt_s=dt),scenarios=scenarios)
    (output_dir/'summary.json').write_text(json.dumps(summary,indent=2))
    fig,ax=plt.subplots(figsize=(9,4))
    for name,rows in all_traces.items():
        if name.startswith('hills') and '_panel_0.0' in name:
            ax.plot([r['time_s']/60 for r in rows],[r['soc_fraction']*100 for r in rows],label=name.split('_panel')[0])
    ax.set(xlabel='Mission replay (minutes)',ylabel='Battery SOC (%)',title='Coupled motor-trace / compute energy replay');ax.legend();fig.tight_layout();fig.savefig(output_dir/'mission.png',dpi=150);plt.close(fig)
    lines=['# 005 — Motor-trace and compute-energy replay','',
           'This experiment connects the DC motor model’s cumulative input energy to the battery ledger. It does not synchronize rigid-body contacts, controller state, GNSS or CPU jobs into a full digital twin. It is an explicit first coupling boundary.','',
           '## Method','',
           'Resample each executed 8 s motor trace by differencing interpolated cumulative Joules at 1 s edges. This conserves its energy. Repeat an assumed 160 s route duty: mild =80  s flat +40  s at 15° drive +40  s idle; hills =40  s flat +80  s at 30° drive +40  s idle. Compare Pi0/10/100% useful duty and panel0/5W, fully crossed (12 scenarios). Propagate 4 h at 10 s energy intervals, capacity 5.55 Wh initial90% reserve20%, 0.85W primary group plus 0.4 W other, the existing assumed Pi transitions, 90% charging/92% discharge efficiencies and1.5W charge limit. A synthetic constant600W/m² at45°C drives real pvlib PVWatts; this is not predicted trail sunshine.','',
           '## Results','',
           '| Profile | Pi useful duty | Panel (W) | Mean motor (W) | Mean total (W) | First unserved (min) |','| --- | ---: | ---: | ---: | ---: | ---: |']
    for r in scenarios:lines.append(f"| {r['profile']} | {r['pi_useful_duty']:.0%} | {r['panel_w']:.0f} | {r['mean_motor_w']:.3f} | {r['mean_total_load_w']:.3f} | {r['first_unserved_s']/60 if r['first_unserved_s'] else '>240'} |")
    lines+=['', '![Mission energy replay](../results/mission/mission.png)','',
            '## Interpretation and limits','',
            'These modeled motor loads differ greatly from the independent energy study’s assumed 20 W moving load. That discrepancy is the useful result: battery sizing is dominated by an unmeasured drive demand. Repeated startup transients, fixed motor constants, no calibrated ESC loss and no terrain-induced stall mean the replay cannot replace measured current. A motor trace that hold s at 30° under its assumed traction does not prove that the separate rigid-body crawler can climb that grade. Neither model is calibrated, and their drivetrains differ. No mission success is inferred from an energy budget.','',
            'Panel input here is a constant sensitivity case; field irradiance, charging protection, SOC-voltage mapping and payload mass remain unvalidated. Reserve clamps served energy and records unserved load rather than silently pretending the mission completed. Exact CSV input hashes are preserved in summary.json. All battery ledgers are checked for conservation.','',
            '## Reproduce','',
            '`MPLCONFIGDIR=/tmp/crawler-mpl XDG_CACHE_HOME=/tmp/crawler-cache .venv/bin/python -m experiments.mission`','',
            'Run the drive model first. Inspect results/mission/summary.json and the12 time-series CSVs. Test resampling energy conservation and the connected ledgers with tests/test_mission.py.']
    (output_dir/'report.md').write_text('\n'.join(lines)+'\n')
    return summary

if __name__=='__main__':run(ROOT/'results/mission')
