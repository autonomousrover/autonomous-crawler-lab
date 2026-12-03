"""Prospectively registered042 followup; preserves all041 policies and raw data."""
import argparse,csv,gzip,json
from pathlib import Path
import numpy as np
from experiments import pi_battery_mission as m

def run(output):
 out=Path(output).resolve()
 if out.exists() and any(out.iterdir()):raise ValueError('Refusing to overwrite042evidence')
 out.mkdir(parents=True,exist_ok=True)
 c=json.loads((m.ROOT/'configs/pi-wake-battery/protocol.json').read_text());plan=json.loads((m.ROOT/'configs/pi-wake-battery/service-priority.json').read_text());packs=json.loads((m.ROOT/'configs/pi-wake-battery/packs.json').read_text())['candidates'];route=m.load_route(m.ROOT);drive=json.loads((m.ROOT/'configs/afton72/mission.json').read_text())['drive'];sun=m.solar_table(c,route)
 # Make each POA time column contiguous; identical numerical input, less copying.
 sun['poa']=np.asfortranarray(sun['poa']);results=[]
 for pack in packs:
  for course in plan['courses']:
   for environment in plan['environments']:
    case=dict(id=f'{pack["id"]}_service_first_{course}_{environment}',pack_id=pack['id'],policy='service_first',course=course,initial_mode='equal_wh',environment=environment,overrides={'defer_motor_for_pending_task':True},raw_base='../../results/pi-service-priority/',source_study='pi-service-priority-042')
    result=m.simulate(c,case,pack,route,sun,drive);steps=result.pop('steps')
    with gzip.open(out/(case['id']+'-steps.csv.gz'),'wt',newline='') as f:w=csv.DictWriter(f,fieldnames=steps[0]);w.writeheader();w.writerows(steps)
    (out/(case['id']+'-events.json')).write_text(json.dumps(dict(events=result['events'],tasks=result.pop('tasks'),wait_intervals_h=result.pop('wait_intervals_h')),separators=(',',':'))+'\n')
    result['trace']=result['trace'][::max(1,len(result['trace'])//900)]+[result['trace'][-1]];results.append(result)
    print(case['id'],round(result['summary']['distance_m'],2),round(result['summary']['service_fraction'],3),flush=True)
 assert len(results)==plan['case_limit']
 (out/'summary.json').write_text(json.dumps({r['id']:r['summary'] for r in results},indent=2)+'\n')
 fields=['id','pack_id','policy','course','initial_mode','environment','distance_m','elevation_gain_m','initial_wh','usable_wh','total_mass_kg','tasks_requested','tasks_completed','tasks_on_time','tasks_missed','service_fraction','solar_wh','load_wh','unserved_wh','completion_h','max_wait_hours','recovered_waits_ge48h','initial_energy_consumed_wh','solar_energy_consumed_wh','selection_gate_met']
 with (out/'comparison.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for r in results:w.writerow({k:(r|r['summary']).get(k) for k in fields})
 data=json.loads((m.ROOT/'results/pi-wake-battery/viewer-data.json').read_text());data['cases']=results;data['scope']=__doc__;data['assumptions'].append('042service-first adds only pending-task propulsion inhibition;041 starvation/forecast outcomes retained separately.');(out/'viewer-data.json').write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 fig,axs=plt.subplots(2,1,figsize=(11,7),layout='constrained')
 old=json.loads((m.ROOT/'results/pi-wake-battery/viewer-data.json').read_text())['cases']
 for environment,style in [('clear','o-'),('lowharvest_recovery','s--')]:
  cases=[r for r in results if r['course']=='synthetic' and r['environment']==environment];cases.sort(key=lambda r:r['summary']['usable_wh']);x=[r['summary']['usable_wh'] for r in cases];axs[0].plot(x,[r['summary']['distance_m'] for r in cases],style,label='service_first '+environment);axs[1].plot(x,[r['summary']['service_fraction']*100 for r in cases],style)
 prior=[r for r in old if r['course']=='synthetic' and r['policy']=='bounded' and r['initial_mode']=='equal_wh' and r['environment']=='clear'];prior.sort(key=lambda r:r['summary']['usable_wh']);axs[0].plot([r['summary']['usable_wh'] for r in prior],[r['summary']['distance_m'] for r in prior],':',color='#b34b3d',label='041bounded (missed service visible)');axs[1].plot([r['summary']['usable_wh'] for r in prior],[r['summary']['service_fraction']*100 for r in prior],':',color='#b34b3d')
 axs[0].set_ylabel('Synthetic uphill chainage (m)');axs[0].legend(fontsize=8);axs[1].set_ylabel('On-time daylight tasks (%)');axs[1].axhline(90,color='black',ls='--',lw=1);axs[1].set_xlabel('Assumed usable energy (Wh); equal initial3.552Wh')
 for ax in axs:ax.grid(alpha=.2)
 fig.suptitle('042service priority versus retained041 tradeoff; fixedP126/21d/model only');fig.savefig(out/'service-priority.svg');plt.close(fig)
 inputs=['experiments/pi_service_priority.py','experiments/pi_battery_mission.py','experiments/pi_wake_control.py','configs/pi-wake-battery/service-priority.json','configs/pi-wake-battery/protocol.json','configs/pi-wake-battery/packs.json','configs/afton72/mission.json','configs/afton72/power-budget.json','experiments/afton_solar_mission.py','experiments/afton_energy_drive.py','experiments/solar_power.py','results/afton/terrain/terrain_pipeline.json','results/afton/mission.json','results/pi-wake-battery/manifest.json','results/pi-wake-battery/viewer-data.json','tests/test_pi_service_priority.py']
 m.manifest(out,inputs,'python -m experiments.pi_service_priority --output '+str(out.relative_to(m.ROOT)))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);run(p.parse_args().output)
